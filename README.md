<div align="center">

# 🔍 TG Eth Explorer Bot

**Explore the Ethereum blockchain directly in Telegram — blocks, transactions, wallets, tokens & gas prices**

[![Deploy to Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https://github.com/Lord1Egypt/TG-EthExplorer-Bot&env=BOT_TOKEN,INFURA_API_KEY,ETHERSCAN_API_KEY,NETWORK&envDescription=BOT_TOKEN+from+%40BotFather.+INFURA_API_KEY+from+infura.io+%28free%29.+ETHERSCAN_API_KEY+from+etherscan.io+%28free%29.+NETWORK%3A+mainnet+%7C+sepolia+%28default%3A+mainnet%29&envLink=https%3A%2F%2Fgithub.com%2FLord1Egypt%2FTG-EthExplorer-Bot%23configuration&project-name=tg-eth-explorer-bot&repository-name=tg-eth-explorer-bot)

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.0-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![Vercel](https://img.shields.io/badge/Vercel-Deploy-000000?logo=vercel&logoColor=white)](https://vercel.com)
[![Ethereum](https://img.shields.io/badge/Ethereum-Mainnet-627EEA?logo=ethereum&logoColor=white)](https://ethereum.org)
[![Infura](https://img.shields.io/badge/Infura-Powered-FF6B35)](https://infura.io)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

</div>

---

## ✨ Features

| Feature | Details |
|---------|---------|
| 📦 Block Explorer | Latest blocks, full block details by number or hash |
| 💳 Transaction Lookup | Tx details, receipt, gas used, status, decoded input |
| 🏦 Address Profiles | ETH balance, USD value, tx count, contract detection |
| 🪙 ERC-20 Tokens | Name, symbol, supply, holders, token balances |
| ⛽ Gas Oracle | Slow/Standard/Fast prices + EIP-1559 base fee + cost estimates |
| 💎 ETH Price | Live USD & BTC price from Etherscan |
| 📋 Tx History | Last 10 transactions for any address |
| 📜 Contract Info | Verified source, compiler, ABI, proxy detection |
| 🌐 Network Stats | Chain ID, block time, ETH supply |
| 🔍 Smart Search | Paste anything — it auto-detects tx/address/block |

---

## 🚀 One-Click Deploy

> Click the button — Vercel will ask for your API keys, then deploy instantly.

[![Deploy to Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https://github.com/Lord1Egypt/TG-EthExplorer-Bot&env=BOT_TOKEN,INFURA_API_KEY,ETHERSCAN_API_KEY,NETWORK&envDescription=BOT_TOKEN+from+%40BotFather.+INFURA_API_KEY+from+infura.io+%28free%29.+ETHERSCAN_API_KEY+from+etherscan.io+%28free%29.+NETWORK%3A+mainnet+%7C+sepolia+%28default%3A+mainnet%29&envLink=https%3A%2F%2Fgithub.com%2FLord1Egypt%2FTG-EthExplorer-Bot%23configuration&project-name=tg-eth-explorer-bot&repository-name=tg-eth-explorer-bot)

After deploying, visit `https://your-app.vercel.app` → setup wizard → click **Set Webhook**.

---

## 🤖 Commands

| Command | Description |
|---------|-------------|
| `/start` | Welcome message |
| `/latest` | Latest 6 Ethereum blocks |
| `/block <number\|hash>` | Full block details |
| `/tx <hash>` | Transaction details + receipt |
| `/address <0x...>` | Address balance, type, recent txs |
| `/txlist <0x...>` | Last 10 transactions |
| `/contract <0x...>` | Contract source & ABI info |
| `/token <0x...>` | ERC-20 token info |
| `/tokenbalance <contract> <wallet>` | Token balance for wallet |
| `/gas` | Gas prices (slow/standard/fast) + cost estimates |
| `/price` | ETH price in USD & BTC |
| `/network` | Network status & chain info |
| `/search <anything>` | Auto-detect and look up |

**Smart Search Examples:**
```
/search 0xa3b4...    → auto-detects address
/search 0xf1e2...    → auto-detects transaction hash (66 chars)
/search 21000000     → auto-detects block number
```

---

## ⚙️ Configuration

| Variable | Description | Required |
|----------|-------------|----------|
| `BOT_TOKEN` | From [@BotFather](https://t.me/BotFather) | ✅ Yes |
| `INFURA_API_KEY` | Free at [infura.io](https://infura.io) — 100K req/day | ✅ Yes |
| `ETHERSCAN_API_KEY` | Free at [etherscan.io](https://etherscan.io/apis) — 100K req/day | ✅ Yes |
| `NETWORK` | `mainnet` \| `sepolia` \| `polygon` (default: `mainnet`) | optional |

### Getting Free API Keys

**Infura:**
1. Sign up at [infura.io](https://infura.io)
2. Create a new project → copy the API Key
3. Free tier: 100,000 requests/day

**Etherscan:**
1. Sign up at [etherscan.io](https://etherscan.io)
2. Go to My Profile → API Keys → Add
3. Free tier: 5 calls/sec, 100,000 calls/day

---

## 🛠️ Manual Deploy

```bash
git clone https://github.com/Lord1Egypt/TG-EthExplorer-Bot
cd TG-EthExplorer-Bot
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your keys
```

```bash
npm i -g vercel
vercel --prod
```

Then visit your Vercel URL → click **Set Webhook**.

---

## 📁 Project Structure

```
TG-EthExplorer-Bot/
├── api/
│   ├── __init__.py
│   └── index.py       # All bot logic + Infura + Etherscan
├── requirements.txt   # Flask + requests only (no web3.py!)
├── runtime.txt        # python-3.11
├── vercel.json
└── .env.example
```

> **No web3.py required** — uses raw JSON-RPC calls via `requests`. Keeps the deployment fast and lightweight.

---

## 🌐 Supported Networks

| Network | `NETWORK` value |
|---------|----------------|
| Ethereum Mainnet | `mainnet` |
| Sepolia Testnet | `sepolia` |
| Polygon | `polygon-mainnet` |

---

<div align="center">

Made with ❤️ by [Lord1Egypt](https://github.com/Lord1Egypt)

⭐ Star this repo if you find it useful!

</div>
