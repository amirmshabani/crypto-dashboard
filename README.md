# Crypto Dashboard with AI Analysis

A cryptocurrency dashboard featuring live market data and AI-powered technical analysis.

## Features

- **Live Market Data**: Real-time prices from CoinGecko API
- **TradingView Charts**: Interactive BTC/USD chart with TradingView widgets
- **AI Analysis Panel**: Technical analysis with:
  - Trend direction (uptrend/downtrend/sideways)
  - RSI (Relative Strength Index) indicator
  - SMA/EMA moving averages
  - Buy/Sell/Hold recommendations with confidence scores
  - Market sentiment analysis

## Quick Start

### Option 1: Double-click `start.bat`

### Option 2: Manual start
```bash
pip install -r requirements.txt
uvicorn app:app --reload
```

Then open: **http://localhost:8000**

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /api/prices` | Fetch all crypto prices |
| `GET /api/analysis/{coin}` | Get AI analysis for specific coin |
| `GET /api/global` | Global market stats |
| `GET /api/sentiment` | Fear & Greed index |

## Supported Coins

BTC, ETH, BNB, SOL, XRP, ADA, DOGE, AVAX, DOT

## Tech Stack

- **Backend**: Python FastAPI
- **Frontend**: HTML/CSS/JavaScript
- **Charts**: TradingView Widgets
- **Data**: CoinGecko API (free, no API key required)
