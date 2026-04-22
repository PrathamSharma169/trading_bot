# 🤖 Binance Futures Testnet Trading Bot

A clean, production-style Python CLI application that places **MARKET**, **LIMIT**, and **STOP_MARKET** orders on the **Binance Futures USDT-M Testnet**.

---

## 📁 Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package marker
│   ├── client.py            # Binance Futures REST API client (signing, HTTP, error handling)
│   ├── orders.py            # Order placement logic + OrderResult dataclass
│   ├── validators.py        # CLI input validation helpers
│   └── logging_config.py   # Structured rotating-file + console logger
├── logs/
│   └── trading_bot.log      # Auto-created at runtime
├── cli.py                   # CLI entry point (argparse)
├── .env                     # API credentials (never commit to git)
├── requirements.txt
└── README.md
```

---

## ⚙️ Setup

### 1. Prerequisites

- Python **3.10+**
- A Binance Futures Testnet account

### 2. Create Testnet Account & API Keys

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in (or register) with your GitHub account
3. Navigate to **API Key** in your account menu
4. Click **Generate** to create a new key pair
5. Copy your **API Key** and **Secret Key** — the secret is shown only once

### 3. Clone / Download

```bash
# If using git
git clone <repo-url>
cd trading_bot

# Or unzip the archive
unzip trading_bot.zip
cd trading_bot
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure `.env`

Edit the `.env` file in the project root:

```dotenv
BINANCE_API_KEY=paste_your_testnet_api_key_here
BINANCE_API_SECRET=paste_your_testnet_api_secret_here
BINANCE_BASE_URL=https://testnet.binancefuture.com
```

> ⚠️ **Never commit your `.env` file to a public repository.**

---

## 🚀 Usage

All commands are run from the project root directory.

### General syntax

```bash
python cli.py \
  --symbol   <SYMBOL>     \   # e.g. BTCUSDT
  --side     <BUY|SELL>   \
  --type     <MARKET|LIMIT|STOP_MARKET> \
  --quantity <QTY>        \
  [--price   <PRICE>]     \   # required for LIMIT
  [--stop-price <PRICE>]  \   # required for STOP_MARKET
  [--time-in-force GTC|IOC|FOK]  \
  [--reduce-only]         \
  [--log-level DEBUG|INFO|WARNING|ERROR] \
  [--dry-run]
```

---

### Examples

#### ✅ Market BUY

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

**Output:**
```
════════════════════════════════════════════════════════════
  📋  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────────
  Symbol      : BTCUSDT
  Side        : BUY
  Order Type  : MARKET
  Quantity    : 0.001
────────────────────────────────────────────────────────────

  ✅  ORDER PLACED SUCCESSFULLY
────────────────────────────────────────────────────────────
  Order ID        : 4751832901
  Client Order ID : x-xcKtGieec7ab1e2e3f4a5b6c
  Symbol          : BTCUSDT
  Side            : BUY
  Type            : MARKET
  Status          : FILLED
  Orig Qty        : 0.001
  Executed Qty    : 0.001
  Avg Fill Price  : 93412.50000
  Timestamp (UTC) : 2025-04-22 10:14:33
════════════════════════════════════════════════════════════
```

#### ✅ Limit SELL

```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 95000
```

#### ✅ Market SELL (short)

```bash
python cli.py --symbol ETHUSDT --side SELL --type MARKET --quantity 0.01
```

#### ✅ Limit BUY with custom Time-In-Force

```bash
python cli.py --symbol BTCUSDT --side BUY --type LIMIT \
  --quantity 0.005 --price 88000 --time-in-force IOC
```

#### ✅ Stop-Market SELL (bonus order type — closes position when price drops)

```bash
python cli.py --symbol BTCUSDT --side SELL --type STOP_MARKET \
  --quantity 0.001 --stop-price 85000
```

#### ✅ Dry Run (validate inputs, don't place order)

```bash
python cli.py --symbol BTCUSDT --side BUY --type LIMIT \
  --quantity 0.001 --price 70000 --dry-run
```

#### ✅ Debug mode (print full API request/response to log file)

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET \
  --quantity 0.001 --log-level DEBUG
```

---

## 📄 Logging

Logs are written to `logs/trading_bot.log` in rotating format (max 5 MB × 3 backups).

| Level   | What is logged |
|---------|----------------|
| `DEBUG` | Full HTTP request params (signature masked) and raw response bodies |
| `INFO`  | Order lifecycle events, successful placements |
| `WARNING` | Non-fatal issues (e.g. ping failures) |
| `ERROR` | API errors, network failures, validation rejections |

Console output shows `WARNING` and above only; full detail is always in the file.

---

## 📐 Architecture

| Layer | File | Responsibility |
|-------|------|----------------|
| **CLI** | `cli.py` | Argument parsing, input validation, display formatting |
| **Orders** | `bot/orders.py` | High-level order functions, `OrderResult` dataclass |
| **Client** | `bot/client.py` | HMAC signing, HTTP requests, error handling |
| **Validators** | `bot/validators.py` | Pure validation helpers, `ValueError` on failure |
| **Logging** | `bot/logging_config.py` | Rotating file + console handler setup |

---

## 🧪 Order Types

| Type | Required params | Notes |
|------|-----------------|-------|
| `MARKET` | `--quantity` | Executes immediately at market price |
| `LIMIT` | `--quantity`, `--price` | Rests in order book until filled or cancelled |
| `STOP_MARKET` *(bonus)* | `--quantity`, `--stop-price` | Triggers a market order when price hits stop level |

---

## ⚠️ Assumptions

1. This bot targets **Binance Futures USDT-M Testnet** (`/fapi/v1/` endpoints). It is **not** compatible with the Spot Testnet.
2. Credentials are loaded exclusively from `.env`. No credentials are ever hardcoded.
3. `timeInForce` defaults to `GTC` for LIMIT orders (configurable via `--time-in-force`).
4. Quantity precision must match the symbol's filter on the testnet (e.g. for BTCUSDT the minimum notional and lot size apply). If you get an error like `-4003` or `-1111`, adjust your `--quantity` or `--price`.
5. The bot places **one-way (BOTH side) positions** by default, consistent with the testnet's default position mode.

---

## 🔧 Troubleshooting

| Error | Likely cause | Fix |
|-------|--------------|-----|
| `BINANCE_API_KEY is not set` | `.env` not configured | Edit `.env` with real testnet keys |
| `[HTTP 400] -1111` | Wrong price/qty precision | Round your values to match the symbol's filters |
| `[HTTP 400] -2019` | Insufficient margin | Add testnet funds from the testnet UI |
| `[HTTP 401] -1022` | Signature mismatch | Check your secret key in `.env`; ensure no extra spaces |
| `Connection error` | Testnet is down / network issue | Retry; check [testnet status](https://testnet.binancefuture.com) |

---

## 📦 Dependencies

| Package | Purpose |
|---------|---------|
| `requests` | HTTP client for REST API calls |
| `python-dotenv` | Load `.env` credentials at runtime |

No Binance SDK is used — all API calls are made via direct REST requests for transparency and control.
