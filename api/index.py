import os
import time
import requests
from datetime import datetime, timezone
from flask import Flask, request, jsonify

app = Flask(__name__)

# ── Config ────────────────────────────────────────────────────────────────────
TOKEN          = os.environ.get("BOT_TOKEN", "")
INFURA_KEY     = os.environ.get("INFURA_API_KEY", "")
ETHERSCAN_KEY  = os.environ.get("ETHERSCAN_API_KEY", "")
NETWORK        = os.environ.get("NETWORK", "mainnet")  # mainnet | sepolia | polygon

INFURA_URL     = f"https://{NETWORK}.infura.io/v3/{INFURA_KEY}"
ESCAN_URL      = "https://api.etherscan.io/v2/api"
ESCAN_WEB      = "https://etherscan.io"

CHAIN_IDS = {"mainnet": 1, "sepolia": 11155111, "polygon": 137}
ESCAN_CHAIN_ID = CHAIN_IDS.get(NETWORK, 1)
TG             = f"https://api.telegram.org/bot{TOKEN}"

BOT_NAME       = "TG Eth Explorer Bot"
BOT_EMOJI      = "🔍"
GITHUB_REPO    = "https://github.com/Lord1Egypt/TG-EthExplorer-Bot"
ENV_VARS       = [
    ("BOT_TOKEN",        "Your Telegram bot token from @BotFather",   "REQUIRED"),
    ("INFURA_API_KEY",   "Free API key from infura.io",               "REQUIRED"),
    ("ETHERSCAN_API_KEY","Free API key from etherscan.io",            "REQUIRED"),
    ("NETWORK",          "mainnet | sepolia | polygon (default: mainnet)", "optional"),
]

# ── Telegram helpers ──────────────────────────────────────────────────────────
def send(chat_id, text, parse_mode="Markdown"):
    requests.post(f"{TG}/sendMessage", json={
        "chat_id": chat_id, "text": text,
        "parse_mode": parse_mode, "disable_web_page_preview": True,
    }, timeout=10)

def action(chat_id, act="typing"):
    requests.post(f"{TG}/sendChatAction",
        json={"chat_id": chat_id, "action": act}, timeout=5)

# ── Infura JSON-RPC ───────────────────────────────────────────────────────────
def rpc(method, params=None):
    if not INFURA_KEY:
        raise Exception("INFURA_API_KEY not configured")
    r = requests.post(INFURA_URL, json={
        "jsonrpc": "2.0", "id": 1, "method": method, "params": params or []
    }, timeout=12)
    data = r.json()
    if "error" in data:
        raise Exception(data["error"].get("message", str(data["error"])))
    return data["result"]

# ── Etherscan REST API ────────────────────────────────────────────────────────
def escan(module, action, **params):
    p = {"chainid": ESCAN_CHAIN_ID, "module": module, "action": action, "apikey": ETHERSCAN_KEY or "YourApiKeyToken"}
    p.update(params)
    r = requests.get(ESCAN_URL, params=p, timeout=12)
    data = r.json()
    if data.get("status") == "0":
        msg = data.get("result", data.get("message", "Unknown error"))
        if "No transactions found" in str(msg) or "No records found" in str(msg):
            return []
        raise Exception(str(msg)[:100])
    return data.get("result")

# ── Conversion helpers ────────────────────────────────────────────────────────
def to_int(hex_val):
    if hex_val is None or hex_val == "0x":
        return 0
    if isinstance(hex_val, int):
        return hex_val
    return int(hex_val, 16)

def wei_to_eth(val):
    if isinstance(val, str):
        val = to_int(val)
    return val / 1e18

def gwei(val):
    if isinstance(val, str):
        val = to_int(val)
    return val / 1e9

def fmt_eth(val):
    eth = wei_to_eth(val)
    if eth == 0:
        return "0 ETH"
    if eth < 0.000001:
        return f"{eth:.10f} ETH"
    if eth < 0.01:
        return f"{eth:.6f} ETH"
    return f"{eth:.4f} ETH"

def fmt_ts(ts_hex):
    ts = to_int(ts_hex)
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

def time_ago(ts_hex):
    ts = to_int(ts_hex)
    diff = int(time.time()) - ts
    if diff < 60:     return f"{diff}s ago"
    if diff < 3600:   return f"{diff//60}m ago"
    if diff < 86400:  return f"{diff//3600}h ago"
    return f"{diff//86400}d ago"

def short(addr, n=6):
    if not addr or len(addr) < 14:
        return addr or "—"
    return f"{addr[:n+2]}…{addr[-4:]}"

def fmt_num(n):
    if n >= 1_000_000_000:
        return f"{n/1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{n/1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n/1_000:.1f}K"
    return str(n)

# ── Etherscan clickable link helpers ─────────────────────────────────────────
def elink_block(num):
    return f"[#{num:,}]({ESCAN_WEB}/block/{num})"

def elink_tx(tx_hash):
    s = str(tx_hash)
    label = f"{s[:10]}…{s[-6:]}"
    return f"[{label}]({ESCAN_WEB}/tx/{s})"

def elink_addr(addr, label=None):
    if not addr or addr == "?":
        return "—"
    s = str(addr)
    lbl = label or f"{s[:8]}…{s[-4:]}"
    return f"[{lbl}]({ESCAN_WEB}/address/{s})"

def elink_token(addr, label=None):
    s = str(addr)
    lbl = label or f"{s[:8]}…{s[-4:]}"
    return f"[{lbl}]({ESCAN_WEB}/token/{s})"

# ── ERC-20 helpers (via eth_call) ─────────────────────────────────────────────
ERC20_SELECTORS = {
    "name":        "0x06fdde03",
    "symbol":      "0x95d89b41",
    "decimals":    "0x313ce567",
    "totalSupply": "0x18160ddd",
}

def erc20_call(contract, fn_selector):
    try:
        return rpc("eth_call", [{"to": contract, "data": fn_selector}, "latest"])
    except Exception:
        return "0x"

def decode_string(hex_data):
    try:
        if not hex_data or hex_data == "0x" or len(hex_data) < 66:
            return None
        data = bytes.fromhex(hex_data[2:])
        if len(data) < 64:
            return None
        length = int.from_bytes(data[32:64], "big")
        if length == 0 or 64 + length > len(data):
            return None
        return data[64:64+length].decode("utf-8", errors="ignore").strip("\x00")
    except Exception:
        return None

def decode_uint(hex_data):
    try:
        if not hex_data or hex_data == "0x":
            return 0
        return int(hex_data, 16)
    except Exception:
        return 0

def get_token_info(contract):
    contract = contract.lower()
    name     = decode_string(erc20_call(contract, ERC20_SELECTORS["name"]))     or "Unknown"
    symbol   = decode_string(erc20_call(contract, ERC20_SELECTORS["symbol"]))   or "???"
    decimals = decode_uint(erc20_call(contract, ERC20_SELECTORS["decimals"]))
    supply   = decode_uint(erc20_call(contract, ERC20_SELECTORS["totalSupply"]))
    return name, symbol, decimals, supply

def get_token_balance(contract, wallet):
    padded = wallet[2:].zfill(64).lower()
    data   = "0x70a08231" + padded
    result = erc20_call(contract, data)
    return decode_uint(result)

# ── Detect input type ─────────────────────────────────────────────────────────
def detect_type(val):
    val = val.strip()
    if val.startswith("0x"):
        if len(val) == 66: return "tx"
        if len(val) == 42: return "address"
        return "block"
    if val.isdigit():      return "block"
    return "unknown"

# ── Command handlers ──────────────────────────────────────────────────────────
def cmd_latest(chat_id):
    action(chat_id)
    block_hex = rpc("eth_blockNumber")
    latest    = to_int(block_hex)

    lines = [f"📦 *Latest Blocks* — tap any to open on Etherscan\n"]
    for i in range(6):
        b = rpc("eth_getBlockByNumber", [hex(latest - i), False])
        if not b:
            continue
        num   = to_int(b["number"])
        txs   = len(b["transactions"])
        age   = time_ago(b["timestamp"])
        gas_u = to_int(b["gasUsed"])
        gas_l = to_int(b["gasLimit"])
        pct   = int(gas_u * 100 / gas_l) if gas_l else 0
        miner = b.get("miner", "")
        lines.append(
            f"{elink_block(num)} | {txs} txs | {age} | ⛽ {pct}% | {elink_addr(miner)}"
        )
    lines.append(f"\n💡 Use `/block <number>` for full block details")
    send(chat_id, "\n".join(lines))


def cmd_block(chat_id, arg):
    action(chat_id)
    arg = arg.strip()
    try:
        if arg.startswith("0x") and len(arg) == 66:
            b = rpc("eth_getBlockByHash", [arg, False])
        elif arg.startswith("0x"):
            b = rpc("eth_getBlockByNumber", [arg, False])
        else:
            b = rpc("eth_getBlockByNumber", [hex(int(arg)), False])
    except Exception as e:
        send(chat_id, f"❌ Block not found: `{str(e)[:100]}`")
        return

    if not b:
        send(chat_id, f"❌ Block `{arg}` not found.")
        return

    num     = to_int(b["number"])
    txs     = len(b["transactions"])
    gas_u   = to_int(b["gasUsed"])
    gas_l   = to_int(b["gasLimit"])
    gas_pct = int(gas_u * 100 / gas_l) if gas_l else 0
    base_fee = fmt_eth(b["baseFeePerGas"]) if b.get("baseFeePerGas") else "N/A (pre-EIP1559)"
    size    = to_int(b.get("size", "0x0"))
    uncles  = len(b.get("uncles", []))
    miner   = b.get("miner", "")

    msg = (
        f"📦 *Block* {elink_block(num)}\n\n"
        f"🕐 Time: `{fmt_ts(b['timestamp'])}` ({time_ago(b['timestamp'])})\n"
        f"🔑 Hash: [{b['hash'][:20]}…{b['hash'][-6:]}]({ESCAN_WEB}/block/{b['hash']})\n"
        f"⬅️ Parent: `{b['parentHash'][:20]}…`\n"
        f"⛏ Miner: {elink_addr(miner)}\n\n"
        f"📊 Transactions: [{txs} txs]({ESCAN_WEB}/txs?block={num})\n"
        f"⛽ Gas Used: `{gas_u:,}` / `{gas_l:,}` ({gas_pct}%)\n"
        f"💸 Base Fee: `{base_fee}`\n"
        f"📏 Size: `{size:,}` bytes\n"
        f"🔢 Nonce: `{b.get('nonce', '?')}`\n"
        f"👴 Uncles: `{uncles}`\n"
    )
    if b.get("difficulty") and to_int(b["difficulty"]) > 0:
        msg += f"⚙️ Difficulty: `{to_int(b['difficulty']):,}`\n"

    msg += f"\n🔗 [View full block on Etherscan]({ESCAN_WEB}/block/{num})"
    send(chat_id, msg)


def cmd_tx(chat_id, tx_hash):
    action(chat_id)
    tx_hash = tx_hash.strip()
    try:
        tx      = rpc("eth_getTransactionByHash", [tx_hash])
        receipt = rpc("eth_getTransactionReceipt", [tx_hash])
    except Exception as e:
        send(chat_id, f"❌ Transaction not found: `{str(e)[:100]}`")
        return

    if not tx:
        send(chat_id, f"❌ Transaction `{tx_hash[:20]}…` not found.")
        return

    if receipt:
        status = "✅ Success" if to_int(receipt.get("status", "0x0")) == 1 else "❌ Failed"
        gas_used = to_int(receipt.get("gasUsed", "0x0"))
        contract_created = receipt.get("contractAddress")
        log_count = len(receipt.get("logs", []))
    else:
        status = "⏳ Pending"
        gas_used = 0
        contract_created = None
        log_count = 0

    gas_price   = to_int(tx.get("gasPrice", "0x0"))
    gas_limit   = to_int(tx.get("gas", "0x0"))
    value       = to_int(tx.get("value", "0x0"))
    tx_fee      = gas_used * gas_price / 1e18
    block_num   = to_int(tx["blockNumber"]) if tx.get("blockNumber") else None
    tx_type     = to_int(tx.get("type", "0x0"))

    max_fee     = tx.get("maxFeePerGas")
    max_prio    = tx.get("maxPriorityFeePerGas")

    from_addr = tx.get("from", "")
    to_addr   = tx.get("to", "")

    msg = (
        f"💳 *Transaction*\n\n"
        f"🔑 Hash: {elink_tx(tx['hash'])}\n"
        f"📊 Status: {status}\n"
    )
    if block_num:
        msg += f"📦 Block: {elink_block(block_num)}\n"
    else:
        msg += f"📦 Block: `Pending`\n"

    msg += f"\n👤 From: {elink_addr(from_addr)}\n"
    if to_addr:
        msg += f"📬 To: {elink_addr(to_addr)}\n"
    else:
        msg += f"📬 To: `Contract Creation`\n"

    if contract_created:
        msg += f"🏭 Contract Created: {elink_addr(contract_created)}\n"

    msg += f"\n💰 Value: `{fmt_eth(value)}`\n"

    if tx_type == 2 and max_fee:
        msg += (
            f"⛽ Gas Limit: `{gas_limit:,}` | Used: `{gas_used:,}`\n"
            f"💸 Max Fee: `{gwei(max_fee):.2f} Gwei`\n"
            f"🎯 Priority Fee: `{gwei(max_prio):.2f} Gwei`\n"
        )
    else:
        msg += (
            f"⛽ Gas: `{gas_limit:,}` limit | `{gas_used:,}` used\n"
            f"💸 Gas Price: `{gwei(gas_price):.2f} Gwei`\n"
        )

    msg += (
        f"🧾 Tx Fee: `{tx_fee:.6f} ETH`\n"
        f"📝 Logs: `{log_count}` events\n"
        f"🔢 Nonce: `{to_int(tx.get('nonce', '0x0'))}`\n"
    )
    msg += f"📑 Type: `{'EIP-1559' if tx_type == 2 else 'Legacy'}`\n"

    input_data = tx.get("input", "0x")
    if input_data and input_data != "0x":
        fn_selector = input_data[:10]
        msg += f"📟 Input: `{fn_selector}…` ({(len(input_data)-2)//2} bytes)\n"

    msg += f"\n🔗 [View on Etherscan]({ESCAN_WEB}/tx/{tx_hash})"
    send(chat_id, msg)


def cmd_address(chat_id, addr):
    action(chat_id)
    addr = addr.strip().lower()
    if not addr.startswith("0x") or len(addr) != 42:
        send(chat_id, "❌ Invalid Ethereum address. Must be 42 chars starting with `0x`.")
        return

    try:
        balance_hex = rpc("eth_getBalance", [addr, "latest"])
        nonce_hex   = rpc("eth_getTransactionCount", [addr, "latest"])
        code        = rpc("eth_getCode", [addr, "latest"])
    except Exception as e:
        send(chat_id, f"❌ Error: `{str(e)[:150]}`")
        return

    balance     = wei_to_eth(balance_hex)
    nonce       = to_int(nonce_hex)
    is_contract = code != "0x" and code != "0x0"

    addr_type = "📜 Smart Contract" if is_contract else "👤 Externally Owned Account (EOA)"

    eth_usd = 0
    try:
        if ETHERSCAN_KEY:
            price_data = escan("stats", "ethprice")
            eth_usd = float(price_data.get("ethusd", 0))
    except Exception:
        pass

    usd_val = balance * eth_usd if eth_usd else 0

    msg = (
        f"🏦 *Address Profile*\n\n"
        f"📬 {elink_addr(addr, addr)}\n\n"
        f"🔖 Type: {addr_type}\n"
        f"💰 Balance: `{balance:.6f} ETH`"
    )
    if usd_val:
        msg += f" ≈ `${usd_val:,.2f}`"
    msg += f"\n📊 Transactions Sent: `{nonce:,}`\n"

    if is_contract:
        code_size = (len(code) - 2) // 2
        msg += f"📏 Bytecode Size: `{code_size:,}` bytes\n"
        try:
            sym = decode_string(erc20_call(addr, ERC20_SELECTORS["symbol"]))
            if sym:
                name, symbol, decimals, supply = get_token_info(addr)
                supply_adj = supply / (10 ** decimals) if decimals else supply
                msg += (
                    f"\n🪙 *ERC-20 Token Detected*\n"
                    f"📛 Name: `{name}` ({symbol})\n"
                    f"🔢 Decimals: `{decimals}`\n"
                    f"💎 Total Supply: `{fmt_num(int(supply_adj))} {symbol}`\n"
                )
        except Exception:
            pass

    if ETHERSCAN_KEY:
        try:
            txs = escan("account", "txlist", address=addr, sort="desc", page=1, offset=5)
            if txs and isinstance(txs, list):
                msg += f"\n📋 *Last {min(5, len(txs))} Transactions:*\n"
                for t in txs[:5]:
                    direction = "📤" if t["from"].lower() == addr else "📥"
                    val = int(t.get("value", 0)) / 1e18
                    ts  = int(t.get("timeStamp", 0))
                    age_s = int(time.time()) - ts
                    if age_s < 3600: age = f"{age_s//60}m ago"
                    elif age_s < 86400: age = f"{age_s//3600}h ago"
                    else: age = f"{age_s//86400}d ago"
                    msg += f"{direction} {elink_tx(t['hash'])} | {val:.4f} ETH | {age}\n"
        except Exception:
            pass

    msg += f"\n🔗 [View on Etherscan]({ESCAN_WEB}/address/{addr})"
    send(chat_id, msg)


def cmd_gas(chat_id):
    action(chat_id)

    gas_price_hex = rpc("eth_gasPrice")
    legacy_gwei = gwei(gas_price_hex)

    msg = f"⛽ *Gas Prices*\n\n"

    if ETHERSCAN_KEY:
        try:
            oracle = escan("gastracker", "gasoracle")
            safe   = float(oracle.get("SafeGasPrice", 0))
            avg    = float(oracle.get("ProposeGasPrice", 0))
            fast   = float(oracle.get("FastGasPrice", 0))
            base   = float(oracle.get("suggestBaseFee", 0))
            msg += (
                f"🐢 Slow (Safe):    `{safe:.1f} Gwei`\n"
                f"🚶 Standard:       `{avg:.1f} Gwei`\n"
                f"🚀 Fast:           `{fast:.1f} Gwei`\n\n"
                f"📊 Base Fee (EIP-1559): `{base:.2f} Gwei`\n"
            )
            eth_usd = 0
            try:
                price_data = escan("stats", "ethprice")
                eth_usd = float(price_data.get("ethusd", 0))
            except Exception:
                pass
            if eth_usd:
                cost_transfer = avg * 21000 / 1e9 * eth_usd
                cost_erc20    = avg * 65000 / 1e9 * eth_usd
                cost_swap     = avg * 150000 / 1e9 * eth_usd
                msg += (
                    f"\n💸 *Estimated Costs (at standard):*\n"
                    f"ETH Transfer: `${cost_transfer:.4f}`\n"
                    f"ERC-20 Transfer: `${cost_erc20:.4f}`\n"
                    f"DEX Swap: `${cost_swap:.4f}`\n"
                )
        except Exception:
            msg += f"📊 Current Gas Price: `{legacy_gwei:.2f} Gwei`\n"
    else:
        msg += f"📊 Current Gas Price: `{legacy_gwei:.2f} Gwei`\n"

    try:
        fee_hist = rpc("eth_feeHistory", ["0x5", "latest", [10, 50, 90]])
        if fee_hist and fee_hist.get("baseFeePerGas"):
            recent_base = [gwei(f) for f in fee_hist["baseFeePerGas"][-3:]]
            msg += f"\n📈 Recent Base Fees: `{' → '.join(f'{b:.2f}' for b in recent_base)} Gwei`\n"
    except Exception:
        pass

    msg += f"\n🔗 [Gas Tracker on Etherscan]({ESCAN_WEB}/gastracker)"
    send(chat_id, msg)


def cmd_price(chat_id):
    action(chat_id)
    try:
        if ETHERSCAN_KEY:
            data    = escan("stats", "ethprice")
            eth_usd = float(data.get("ethusd", 0))
            eth_btc = float(data.get("ethbtc", 0))
            ts      = int(data.get("ethusd_timestamp", 0))
            updated = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%H:%M UTC") if ts else "?"
            msg = (
                f"💎 *Ethereum (ETH)*\n\n"
                f"💵 USD: `${eth_usd:,.2f}`\n"
                f"₿  BTC: `{eth_btc:.6f} BTC`\n\n"
                f"🕐 Updated: {updated}\n"
                f"_Source: Etherscan_\n\n"
                f"🔗 [ETH on Etherscan]({ESCAN_WEB}/token/0xeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee)"
            )
        else:
            r = requests.get(
                "https://api.coingecko.com/api/v3/simple/price",
                params={"ids": "ethereum", "vs_currencies": "usd,btc", "include_24hr_change": "true"},
                timeout=10
            ).json()
            eth_usd = r["ethereum"]["usd"]
            eth_btc = r["ethereum"]["btc"]
            change  = r["ethereum"].get("usd_24h_change", 0)
            em = "🟢" if change >= 0 else "🔴"
            msg = (
                f"💎 *Ethereum (ETH)*\n\n"
                f"💵 USD: `${eth_usd:,.2f}` {em} `{change:+.2f}%`\n"
                f"₿  BTC: `{eth_btc:.6f} BTC`\n\n"
                f"_Source: CoinGecko_"
            )
        send(chat_id, msg)
    except Exception as e:
        send(chat_id, f"❌ Error fetching price: `{str(e)[:150]}`")


def cmd_token(chat_id, contract):
    action(chat_id)
    contract = contract.strip().lower()
    if not contract.startswith("0x") or len(contract) != 42:
        send(chat_id, "❌ Invalid contract address.")
        return
    try:
        name, symbol, decimals, supply = get_token_info(contract)
        supply_adj = supply / (10 ** decimals) if decimals else supply
        code = rpc("eth_getCode", [contract, "latest"])
        is_verified = False

        msg = (
            f"🪙 *ERC-20 Token Info*\n\n"
            f"📛 Name: `{name}`\n"
            f"🔤 Symbol: `{symbol}`\n"
            f"🔢 Decimals: `{decimals}`\n"
            f"💎 Total Supply: `{supply_adj:,.2f} {symbol}`\n"
            f"📬 Contract: {elink_token(contract, contract)}\n"
            f"📏 Code Size: `{(len(code)-2)//2:,}` bytes\n"
        )

        if ETHERSCAN_KEY:
            try:
                tinfo = escan("token", "tokeninfo", contractaddress=contract)
                if tinfo and isinstance(tinfo, list) and tinfo:
                    t = tinfo[0]
                    if t.get("website"):
                        msg += f"🌐 Website: {t['website']}\n"
                    if t.get("holdersCount"):
                        msg += f"👥 Holders: `{int(t['holdersCount']):,}`\n"
                    is_verified = bool(t.get("blueCheckmark"))
                    if is_verified:
                        msg += f"✅ Verified on Etherscan\n"
            except Exception:
                pass
            try:
                hcount = escan("token", "tokenholdercount", contractaddress=contract)
                if hcount:
                    msg += f"👥 Holders: `{int(hcount):,}`\n"
            except Exception:
                pass

        msg += f"\n🔗 [View on Etherscan]({ESCAN_WEB}/token/{contract})"
        send(chat_id, msg)
    except Exception as e:
        send(chat_id, f"❌ Error: `{str(e)[:200]}`")


def cmd_token_balance(chat_id, args):
    parts = args.split()
    if len(parts) < 2:
        send(chat_id, "❌ Usage: `/tokenbalance <contract> <wallet>`")
        return
    contract, wallet = parts[0].strip().lower(), parts[1].strip().lower()
    action(chat_id)
    try:
        _, symbol, decimals, _ = get_token_info(contract)
        raw_balance = get_token_balance(contract, wallet)
        balance = raw_balance / (10 ** decimals) if decimals else raw_balance
        send(chat_id,
            f"🪙 *Token Balance*\n\n"
            f"📬 Wallet: {elink_addr(wallet, wallet)}\n"
            f"📜 Token: {elink_token(contract, contract)}\n\n"
            f"💰 Balance: `{balance:,.6f} {symbol}`\n\n"
            f"🔗 [View on Etherscan]({ESCAN_WEB}/token/{contract}?a={wallet})"
        )
    except Exception as e:
        send(chat_id, f"❌ Error: `{str(e)[:200]}`")


def cmd_txlist(chat_id, addr):
    action(chat_id)
    addr = addr.strip().lower()
    if not ETHERSCAN_KEY:
        send(chat_id, "⚠️ `ETHERSCAN_API_KEY` not configured. `/txlist` requires Etherscan.")
        return
    try:
        txs = escan("account", "txlist", address=addr, sort="desc", page=1, offset=10)
        if not txs:
            send(chat_id, f"ℹ️ No transactions found for `{addr}`")
            return
        lines = [f"📋 *Last {len(txs)} Transactions*\n{elink_addr(addr, addr)}\n"]
        for t in txs:
            direction = "📤 OUT" if t["from"].lower() == addr else "📥 IN"
            val = int(t.get("value", 0)) / 1e18
            ts  = int(t.get("timeStamp", 0))
            age_s = int(time.time()) - ts
            if age_s < 3600:   age = f"{age_s//60}m"
            elif age_s < 86400: age = f"{age_s//3600}h"
            else:               age = f"{age_s//86400}d"
            status = "✅" if t.get("isError") == "0" else "❌"
            lines.append(f"{status} {direction} | {elink_tx(t['hash'])} | {val:.4f} ETH | {age}")
        lines.append(f"\n🔗 [View all on Etherscan]({ESCAN_WEB}/address/{addr})")
        send(chat_id, "\n".join(lines))
    except Exception as e:
        send(chat_id, f"❌ Error: `{str(e)[:200]}`")


def cmd_contract(chat_id, addr):
    action(chat_id)
    addr = addr.strip().lower()
    if not ETHERSCAN_KEY:
        send(chat_id, "⚠️ `ETHERSCAN_API_KEY` required for contract source lookup.")
        return
    try:
        result = escan("contract", "getsourcecode", address=addr)
        if not result or not isinstance(result, list):
            send(chat_id, "❌ No source code found.")
            return
        c = result[0]
        name         = c.get("ContractName") or "Unknown"
        compiler     = c.get("CompilerVersion") or "Unknown"
        optimized    = c.get("OptimizationUsed") == "1"
        license_type = c.get("LicenseType") or "None"
        abi_len      = len(c.get("ABI") or "")
        source_len   = len(c.get("SourceCode") or "")
        proxy        = c.get("Proxy") == "1"
        impl         = c.get("Implementation") or ""

        msg = (
            f"📜 *Contract Info*\n\n"
            f"📬 {elink_addr(addr, addr)}\n\n"
            f"📛 Name: `{name}`\n"
            f"🔧 Compiler: `{compiler}`\n"
            f"⚡ Optimized: `{'Yes' if optimized else 'No'}`\n"
            f"📄 License: `{license_type}`\n"
            f"{'✅' if source_len > 0 else '❌'} Source Code: `{'Verified' if source_len > 0 else 'Not Verified'}`\n"
            f"📊 ABI Size: `{abi_len} chars`\n"
        )
        if proxy and impl:
            msg += f"🔄 Proxy → Implementation: {elink_addr(impl, impl)}\n"

        msg += f"\n🔗 [View on Etherscan]({ESCAN_WEB}/address/{addr}#code)"
        send(chat_id, msg)
    except Exception as e:
        send(chat_id, f"❌ Error: `{str(e)[:200]}`")


def cmd_network(chat_id):
    action(chat_id)
    try:
        block_hex   = rpc("eth_blockNumber")
        chain_id    = rpc("eth_chainId")
        latest_num  = to_int(block_hex)
        latest_b    = rpc("eth_getBlockByNumber", [block_hex, False])
        gas_price   = gwei(rpc("eth_gasPrice"))

        chain_names = {
            1: "Ethereum Mainnet",
            11155111: "Sepolia Testnet",
            137: "Polygon Mainnet",
            80001: "Polygon Mumbai",
        }
        chain_id_int = to_int(chain_id)
        chain_name   = chain_names.get(chain_id_int, f"Chain #{chain_id_int}")

        block_time_s = ""
        try:
            prev = rpc("eth_getBlockByNumber", [hex(latest_num - 10), False])
            diff = to_int(latest_b["timestamp"]) - to_int(prev["timestamp"])
            block_time_s = f"`{diff/10:.1f}s` avg"
        except Exception:
            pass

        msg = (
            f"🌐 *Network Status*\n\n"
            f"⛓ Network: `{chain_name}`\n"
            f"🔢 Chain ID: `{chain_id_int}`\n"
            f"📦 Latest Block: {elink_block(latest_num)}\n"
            f"🕐 Block Time: {block_time_s}\n"
            f"⛽ Gas Price: `{gas_price:.2f} Gwei`\n"
        )

        if ETHERSCAN_KEY:
            try:
                stats = escan("stats", "ethsupply")
                supply = int(stats) / 1e18
                msg += f"💎 ETH Supply: `{supply:,.0f} ETH`\n"
            except Exception:
                pass

        msg += f"\n🔗 [Etherscan Network Stats]({ESCAN_WEB}/charts)"
        send(chat_id, msg)
    except Exception as e:
        send(chat_id, f"❌ Error: `{str(e)[:200]}`")


def cmd_search(chat_id, query):
    query = query.strip()
    dtype = detect_type(query)
    if dtype == "tx":
        send(chat_id, f"🔍 Detected: Transaction — fetching details…")
        cmd_tx(chat_id, query)
    elif dtype == "address":
        send(chat_id, f"🔍 Detected: Address — fetching profile…")
        cmd_address(chat_id, query)
    elif dtype == "block":
        send(chat_id, f"🔍 Detected: Block `{query}` — fetching details…")
        cmd_block(chat_id, query)
    else:
        send(chat_id, "❌ Could not detect input type.\n\n"
             "Supported formats:\n"
             "• Transaction hash: `0x` + 64 hex chars\n"
             "• Address: `0x` + 40 hex chars\n"
             "• Block number: digits only (e.g. `21000000`)")


# ── Usage + examples for each command ────────────────────────────────────────
EXAMPLE_BLOCK   = "21000000"
EXAMPLE_ADDR    = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"  # Vitalik
EXAMPLE_USDT    = "0xdAC17F958D2ee523a2206206994597C13D831ec7"  # USDT
EXAMPLE_USDC    = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"  # USDC
EXAMPLE_UNI     = "0x1f9840a85d5aF5bf1D1762F925BDADdC4201F984"  # UNI
EXAMPLE_TX      = "0x5c504ed432cb51138bcf09aa5e8a410dd4a1e204ef84bfed1be16dfba1b22060"

USAGE = {
    "block": (
        "❌ Usage: `/block <number|hash>`\n\n"
        "📖 *Examples:*\n"
        f"• `/block {EXAMPLE_BLOCK}` — by block number\n"
        "• `/block 0xd4e56740f876aef8c010b86a40d5f56745a118d0864d9b9bc9de6c` — by hash\n\n"
        "💡 Tap the block number in the result to open it on Etherscan"
    ),
    "tx": (
        "❌ Usage: `/tx <transaction_hash>`\n\n"
        "📖 *Example:*\n"
        f"`/tx {EXAMPLE_TX}`\n\n"
        "💡 Transaction hash is `0x` followed by 64 hex characters\n"
        "Tap the hash in the result to view full details on Etherscan"
    ),
    "address": (
        "❌ Usage: `/address <0x...>`\n\n"
        "📖 *Examples:*\n"
        f"• `/address {EXAMPLE_ADDR}` — Vitalik Buterin\n"
        f"• `/address {EXAMPLE_USDT}` — USDT contract\n\n"
        "💡 Address is `0x` followed by 40 hex characters\n"
        "Tap the address in the result to open it on Etherscan"
    ),
    "txlist": (
        "❌ Usage: `/txlist <0x...>`\n\n"
        "📖 *Example:*\n"
        f"`/txlist {EXAMPLE_ADDR}` — Vitalik's last 10 transactions\n\n"
        "💡 Each transaction hash in the result is clickable → opens on Etherscan"
    ),
    "contract": (
        "❌ Usage: `/contract <0x...>`\n\n"
        "📖 *Examples:*\n"
        f"• `/contract {EXAMPLE_USDT}` — USDT (Tether)\n"
        f"• `/contract {EXAMPLE_USDC}` — USDC (Circle)\n\n"
        "💡 Shows compiler version, source verification status, and ABI size"
    ),
    "token": (
        "❌ Usage: `/token <contract_address>`\n\n"
        "📖 *Examples:*\n"
        f"• `/token {EXAMPLE_USDT}` — USDT (Tether)\n"
        f"• `/token {EXAMPLE_USDC}` — USDC\n"
        f"• `/token {EXAMPLE_UNI}` — UNI (Uniswap)\n\n"
        "💡 Shows name, symbol, decimals, total supply, and holder count"
    ),
    "tokenbalance": (
        "❌ Usage: `/tokenbalance <contract> <wallet>`\n\n"
        "📖 *Example:*\n"
        f"`/tokenbalance {EXAMPLE_USDT} {EXAMPLE_ADDR}`\n"
        "↑ USDT balance of Vitalik's address\n\n"
        "💡 First arg = token contract, second arg = wallet address"
    ),
    "search": (
        "❌ Usage: `/search <tx_hash|address|block_number>`\n\n"
        "📖 *Examples:*\n"
        f"• `/search {EXAMPLE_BLOCK}` — block lookup\n"
        f"• `/search {EXAMPLE_ADDR}` — address lookup\n"
        f"• `/search {EXAMPLE_TX}` — transaction lookup\n\n"
        "💡 Auto-detects type from format — no need to specify"
    ),
}

# ── Main message processor ────────────────────────────────────────────────────
HELP_TEXT = (
    "🔍 *ETH Explorer Bot — Commands*\n\n"
    "`/latest` — Latest 6 blocks (clickable → Etherscan)\n"
    "`/block <number|hash>` — Full block details\n"
    "`/tx <hash>` — Transaction details\n"
    "`/address <addr>` — Address profile & balance\n"
    "`/txlist <addr>` — Last 10 transactions\n"
    "`/contract <addr>` — Contract source & ABI info\n"
    "`/token <contract>` — ERC-20 token info\n"
    "`/tokenbalance <contract> <wallet>` — Token balance\n"
    "`/gas` — Current gas prices\n"
    "`/price` — ETH price in USD\n"
    "`/network` — Network stats\n"
    "`/search <anything>` — Auto-detect & look up\n\n"
    "💡 *Tip:* All blocks, addresses, and tx hashes are clickable links → open directly on Etherscan\n\n"
    f"📖 *Quick examples:*\n"
    f"• `/block {EXAMPLE_BLOCK}`\n"
    f"• `/address {EXAMPLE_ADDR}` (Vitalik)\n"
    f"• `/token {EXAMPLE_USDT}` (USDT)"
)

WELCOME = (
    "👋 Welcome to *TG Eth Explorer Bot*!\n\n"
    "Explore the Ethereum blockchain directly in Telegram.\n"
    "All blocks, addresses, and transactions link directly to Etherscan.\n\n"
    + HELP_TEXT
)


def process(update):
    msg = update.get("message") or update.get("edited_message")
    if not msg:
        return
    chat_id = msg["chat"]["id"]
    text    = msg.get("text", "")
    if not text:
        return

    parts = text.split(maxsplit=1)
    cmd   = parts[0].lstrip("/").split("@")[0].lower()
    arg   = parts[1].strip() if len(parts) > 1 else ""

    if not INFURA_KEY and cmd not in ("start", "help"):
        send(chat_id, "⚠️ `INFURA_API_KEY` not configured. Please add it in Vercel env vars.")
        return

    try:
        if cmd == "start":
            send(chat_id, WELCOME)
        elif cmd == "help":
            send(chat_id, HELP_TEXT)
        elif cmd == "latest":
            cmd_latest(chat_id)
        elif cmd == "block":
            if not arg:
                send(chat_id, USAGE["block"])
            else:
                cmd_block(chat_id, arg)
        elif cmd == "tx":
            if not arg:
                send(chat_id, USAGE["tx"])
            else:
                cmd_tx(chat_id, arg)
        elif cmd == "address":
            if not arg:
                send(chat_id, USAGE["address"])
            else:
                cmd_address(chat_id, arg)
        elif cmd == "txlist":
            if not arg:
                send(chat_id, USAGE["txlist"])
            else:
                cmd_txlist(chat_id, arg)
        elif cmd == "contract":
            if not arg:
                send(chat_id, USAGE["contract"])
            else:
                cmd_contract(chat_id, arg)
        elif cmd == "token":
            if not arg:
                send(chat_id, USAGE["token"])
            else:
                cmd_token(chat_id, arg)
        elif cmd == "tokenbalance":
            if not arg:
                send(chat_id, USAGE["tokenbalance"])
            else:
                cmd_token_balance(chat_id, arg)
        elif cmd == "gas":
            cmd_gas(chat_id)
        elif cmd == "price":
            cmd_price(chat_id)
        elif cmd == "network":
            cmd_network(chat_id)
        elif cmd == "search":
            if not arg:
                send(chat_id, USAGE["search"])
            else:
                cmd_search(chat_id, query=arg)
    except Exception as e:
        send(chat_id, f"❌ Error: `{str(e)[:200]}`")


# ── Setup page ────────────────────────────────────────────────────────────────
def setup_page_html(host):
    webhook_url = "https://{}/webhook".format(host)
    has_token   = bool(TOKEN)
    rows = "".join(
        "<tr><td><code>{v}</code></td><td>{d}</td>"
        "<td style='color:{c};font-weight:600'>{r}</td></tr>".format(
            v=v, d=d, r=r,
            c="#3fb950" if r.lower() == "optional" else "#f85149"
        )
        for v, d, r in ENV_VARS
    )
    h = ""
    h += "<!DOCTYPE html><html lang='en'>"
    h += "<head><meta charset='UTF-8'>"
    h += "<meta name='viewport' content='width=device-width,initial-scale=1'>"
    h += "<title>" + BOT_EMOJI + " " + BOT_NAME + " Setup</title>"
    h += "<style>"
    h += "*{box-sizing:border-box;margin:0;padding:0}"
    h += "body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#0d1117;color:#c9d1d9;padding:32px 16px}"
    h += ".wrap{max-width:780px;margin:auto}"
    h += "header{text-align:center;padding:32px 0 24px}"
    h += "header h1{font-size:2.2rem;color:#f0f6fc;margin-bottom:8px}"
    h += "header p{color:#8b949e;font-size:1rem}"
    h += ".card{background:#161b22;border:1px solid #30363d;border-radius:12px;padding:28px;margin-bottom:20px}"
    h += ".card h2{font-size:.92rem;color:#8b949e;font-weight:600;text-transform:uppercase;letter-spacing:.06em;margin-bottom:16px;display:flex;align-items:center;gap:10px}"
    h += ".sn{background:#1f6feb;color:#fff;border-radius:50%;width:26px;height:26px;display:inline-flex;align-items:center;justify-content:center;font-size:.8rem;font-weight:700;flex-shrink:0}"
    h += "p{color:#8b949e;line-height:1.6;margin-bottom:12px}"
    h += ".warn{background:#2d1b00;border:1px solid #bb8009;border-radius:8px;padding:14px;margin:14px 0;color:#e3b341;font-size:.9rem}"
    h += "table{width:100%;border-collapse:collapse;margin:16px 0;font-size:.9rem}"
    h += "th{text-align:left;color:#8b949e;padding:8px 12px;border-bottom:1px solid #30363d;font-weight:600}"
    h += "td{padding:10px 12px;border-bottom:1px solid #21262d;vertical-align:top}"
    h += "td:first-child{font-family:monospace}"
    h += "code{background:#21262d;padding:2px 7px;border-radius:5px;font-family:monospace;font-size:.88rem}"
    h += ".wh{background:#21262d;border:1px solid #30363d;border-radius:8px;padding:12px 16px;margin:14px 0;font-family:monospace;font-size:.9rem;word-break:break-all;color:#79c0ff}"
    h += ".btn{display:inline-flex;align-items:center;gap:8px;padding:11px 22px;border-radius:8px;font-weight:600;font-size:.95rem;cursor:pointer;text-decoration:none;border:none;transition:.15s}"
    h += ".bp{background:#238636;color:#fff} .bp:hover{background:#2ea043}"
    h += ".bs{background:#21262d;color:#c9d1d9;border:1px solid #30363d} .bs:hover{background:#30363d}"
    h += ".acts{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}"
    h += "#result{margin-top:16px;padding:12px 16px;border-radius:8px;display:none}"
    h += ".rok{background:#0d2818;border:1px solid #238636;color:#3fb950}"
    h += ".rerr{background:#2d0000;border:1px solid #b62324;color:#f85149}"
    h += ".badge{display:inline-flex;align-items:center;gap:6px;padding:4px 12px;border-radius:20px;font-size:.82rem;font-weight:600;margin-top:10px}"
    h += ".badge-ok{background:#0d2818;border:1px solid #238636;color:#3fb950}"
    h += ".badge-err{background:#2d0000;border:1px solid #b62324;color:#f85149}"
    h += "footer{text-align:center;margin-top:48px;padding-bottom:32px;color:#484f58;font-size:.88rem}"
    h += "footer a{color:#58a6ff;text-decoration:none}"
    h += "</style></head>"
    h += "<body><div class='wrap'>"
    h += "<header>"
    h += "<h1>" + BOT_EMOJI + " " + BOT_NAME + " Setup</h1>"
    h += "<p>Explore the Ethereum blockchain directly in Telegram</p>"
    badge_cls  = "badge-ok"  if has_token else "badge-err"
    badge_icon = "&#x2705;"  if has_token else "&#x274C;"
    h += "<div class='badge " + badge_cls + "'>" + badge_icon + " BOT_TOKEN: " + ("Configured" if has_token else "Not set") + "</div>"
    h += "</header>"
    h += "<div class='card'>"
    h += "<h2><span class='sn'>1</span>Add Environment Variables in Vercel</h2>"
    h += "<p>Add all required keys in <strong>Vercel &rarr; Settings &rarr; Environment Variables</strong>, then redeploy.</p>"
    h += "<div class='warn'>&#x26A0;&#xFE0F; You need a free <strong>Infura</strong> key (infura.io) and a free <strong>Etherscan</strong> key (etherscan.io) for full functionality.</div>"
    h += "<table><tr><th>Variable</th><th>Description</th><th>Status</th></tr>" + rows + "</table>"
    h += "<p style='font-size:.88rem;color:#6e7681'>After adding, click <strong>Redeploy</strong> in Vercel (Deployments &rarr; &hellip; &rarr; Redeploy).</p>"
    h += "</div>"
    h += "<div class='card'>"
    h += "<h2><span class='sn'>2</span>Register the Webhook</h2>"
    h += "<div class='wh'>&#x1F310; " + webhook_url + "</div>"
    h += "<div class='acts'>"
    h += "<button class='btn bp' onclick=\"doWH(&quot;set&quot;)\">&#x2705; Set Webhook (start bot)</button>"
    h += "<button class='btn bs' onclick=\"doWH(&quot;info&quot;)\">&#x2139;&#xFE0F; Webhook Info</button>"
    h += "</div><div id='result'></div>"
    h += "</div>"
    h += "<div class='card'>"
    h += "<h2><span class='sn'>3</span>Test Your Bot</h2>"
    h += "<p>Send <code>/latest</code> to see the latest Ethereum blocks — each block is a clickable link to Etherscan.</p>"
    h += "<p>Try <code>/block 21000000</code>, <code>/address 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045</code> (Vitalik), or <code>/token 0xdAC17F958D2ee523a2206206994597C13D831ec7</code> (USDT).</p>"
    h += "</div>"
    h += "<footer>"
    h += "<p>" + BOT_EMOJI + " " + BOT_NAME + " &middot; <a href='" + GITHUB_REPO + "' target='_blank'>View on GitHub</a></p>"
    h += "<p style='margin-top:6px'>Made with &#x2764;&#xFE0F; by <a href='https://github.com/Lord1Egypt' target='_blank'>Lord1Egypt</a></p>"
    h += "</footer></div>"
    h += "<script>"
    h += "async function doWH(a){"
    h += "const el=document.getElementById('result');"
    h += "el.style.display='block';el.className='';el.textContent='\\u23F3 Working\\u2026';"
    h += "try{const r=await fetch('/setup?action='+a);const d=await r.json();"
    h += "el.className=d.ok?'rok':'rerr';el.textContent=d.ok?'\\u2705 '+d.message:'\\u274C '+d.message;"
    h += "}catch(e){el.className='rerr';el.textContent='\\u274C '+e.message;}}"
    h += "</script></body></html>"
    return h


# ── Flask routes ──────────────────────────────────────────────────────────────
@app.route("/", methods=["GET"])
def home():
    host = (
        os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")
        or os.environ.get("VERCEL_URL")
        or request.host
    )
    return setup_page_html(host)


@app.route("/setup", methods=["GET"])
def setup():
    if not TOKEN:
        return jsonify({"ok": False, "message": "BOT_TOKEN not set in Vercel env vars."})
    action_type = request.args.get("action", "set")
    host = (
        os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")
        or os.environ.get("VERCEL_URL")
        or request.host
    )
    wh = f"https://{host}/webhook"
    try:
        if action_type == "set":
            r = requests.get(f"{TG}/setWebhook", params={"url": wh}, timeout=10).json()
            return jsonify({"ok": r.get("ok", False),
                "message": f"Webhook set to {wh}" if r.get("ok") else str(r.get("description", r))})
        elif action_type == "info":
            r = requests.get(f"{TG}/getWebhookInfo", timeout=10).json()
            info = r.get("result", {})
            return jsonify({"ok": True,
                "message": f"URL: {info.get('url','none')} | Pending: {info.get('pending_update_count',0)}"})
    except Exception as e:
        return jsonify({"ok": False, "message": str(e)})
    return jsonify({"ok": False, "message": "Unknown action"})


@app.route("/webhook", methods=["POST"])
def webhook():
    update = request.get_json(silent=True)
    if update:
        try:
            process(update)
        except Exception:
            pass
    return jsonify({"ok": True})


handler = app
