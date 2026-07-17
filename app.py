from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import httpx
import numpy as np
from datetime import datetime
from pathlib import Path

app = FastAPI(title="Crypto Dashboard API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

COINGECKO_BASE = "https://api.coingecko.com/api/v3"

COIN_IDS = [
    "bitcoin", "ethereum", "tether", "binancecoin", "solana",
    "ripple", "cardano", "dogecoin", "avalanche-2", "polkadot"
]

COIN_NAMES = {
    "bitcoin": "Bitcoin", "ethereum": "Ethereum", "tether": "Tether",
    "binancecoin": "BNB", "solana": "Solana", "ripple": "XRP",
    "cardano": "Cardano", "dogecoin": "Dogecoin", "avalanche-2": "Avalanche",
    "polkadot": "Polkadot"
}

BASE_DIR = Path(__file__).parent


def calc_rsi(prices: list[float], period: int = 14) -> float:
    if len(prices) < period + 1:
        return 50.0
    deltas = np.diff(prices)
    gains = np.where(deltas > 0, deltas, 0)
    losses = np.where(deltas < 0, -deltas, 0)
    avg_gain = np.mean(gains[-period:])
    avg_loss = np.mean(losses[-period:])
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 2)


def calc_sma(prices: list[float], period: int) -> float:
    if len(prices) < period:
        return prices[-1] if prices else 0
    return round(float(np.mean(prices[-period:])), 2)


def calc_ema(prices: list[float], period: int) -> float:
    if len(prices) < period:
        return prices[-1] if prices else 0
    multiplier = 2 / (period + 1)
    ema = float(np.mean(prices[:period]))
    for price in prices[period:]:
        ema = (price - ema) * multiplier + ema
    return round(ema, 2)


def analyze_trend(prices: list[float]) -> dict:
    if len(prices) < 20:
        return {"direction": "sideways", "strength": 50, "description": "Not enough price data for analysis"}

    sma_7 = calc_sma(prices, 7)
    sma_25 = calc_sma(prices, 25)
    current = prices[-1]
    rsi = calc_rsi(prices)

    if sma_25 == 0:
        sma_25 = current

    if sma_7 > sma_25 and current > sma_7:
        direction = "uptrend"
        strength = min(95, 60 + ((current - sma_25) / sma_25) * 500)
    elif sma_7 < sma_25 and current < sma_7:
        direction = "downtrend"
        strength = min(95, 60 + ((sma_25 - current) / sma_25) * 500)
    else:
        direction = "sideways"
        strength = max(20, 50 - abs(current - sma_25) / sma_25 * 200)

    return {
        "direction": direction,
        "strength": round(float(strength), 1),
        "sma_7": sma_7,
        "sma_25": sma_25,
        "rsi": rsi,
        "current_price": current,
        "description": _trend_desc(direction, rsi)
    }


def _trend_desc(direction: str, rsi: float) -> str:
    if direction == "uptrend":
        if rsi > 70:
            return "Strong uptrend but RSI suggests overbought conditions. Consider taking profits."
        return "Price is trending upward with bullish momentum. Favorable for long positions."
    elif direction == "downtrend":
        if rsi < 30:
            return "Downtrend with oversold conditions. Potential bounce opportunity ahead."
        return "Price is declining with bearish pressure. Caution advised for holders."
    else:
        return "Market is consolidating. Wait for a clear breakout before entering positions."


def generate_recommendation(trend: dict) -> dict:
    direction = trend["direction"]
    rsi = trend["rsi"]
    strength = trend["strength"]

    if direction == "uptrend" and rsi < 70:
        action = "BUY"
        confidence = min(90, strength + 10)
    elif direction == "uptrend" and rsi >= 70:
        action = "HOLD"
        confidence = max(40, 70 - (rsi - 70) * 2)
    elif direction == "downtrend" and rsi > 30:
        action = "SELL"
        confidence = min(85, strength + 5)
    elif direction == "downtrend" and rsi <= 30:
        action = "HOLD"
        confidence = max(40, 70 - (30 - rsi) * 2)
    else:
        action = "HOLD"
        confidence = max(30, 50 - strength * 0.3)

    color_map = {"BUY": "#10B981", "SELL": "#EF4444", "HOLD": "#F59E0B"}

    return {
        "action": action,
        "confidence": round(float(confidence), 1),
        "color": color_map[action],
        "reason": _rec_reason(action, rsi, direction)
    }


def _rec_reason(action: str, rsi: float, direction: str) -> str:
    if action == "BUY":
        return f"Bullish {direction} confirmed. RSI at {rsi} - room for upside."
    elif action == "SELL":
        return f"Bearish {direction} active. RSI at {rsi} - momentum favors sellers."
    return f"Market {direction}. RSI at {rsi} - no clear edge, stay sidelined."


@app.get("/api/prices")
async def get_prices():
    async with httpx.AsyncClient(timeout=30.0) as client:
        res = await client.get(
            f"{COINGECKO_BASE}/coins/markets",
            params={
                "vs_currency": "usd",
                "ids": ",".join(COIN_IDS),
                "order": "market_cap_desc",
                "sparkline": "true",
                "price_change_percentage": "1h,24h,7d"
            }
        )
        data = res.json()

    results = []
    for coin in data:
        results.append({
            "id": coin["id"],
            "name": coin["name"],
            "symbol": coin["symbol"].upper(),
            "price": coin["current_price"],
            "change_24h": coin.get("price_change_percentage_24h", 0),
            "market_cap": coin.get("market_cap", 0),
            "volume": coin.get("total_volume", 0),
            "rank": coin.get("market_cap_rank", 0),
            "sparkline": coin.get("sparkline_in_7d", {}).get("price", [])
        })

    return {"coins": results, "updated": datetime.utcnow().isoformat()}


@app.get("/api/analysis/{coin_id}")
async def get_analysis(coin_id: str):
    if coin_id not in COIN_IDS:
        return JSONResponse(status_code=400, content={"error": f"Unknown coin: {coin_id}. Valid: {COIN_IDS}"})

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.get(
                f"{COINGECKO_BASE}/coins/{coin_id}/market_chart",
                params={"vs_currency": "usd", "days": 30}
            )
            chart = res.json()

        prices = [p[1] for p in chart.get("prices", [])]
        if len(prices) < 10:
            return JSONResponse(status_code=400, content={"error": "Insufficient data for analysis"})

        trend = analyze_trend(prices)
        recommendation = generate_recommendation(trend)

        price_24h_ago = prices[-min(25, len(prices))]
        change_24h = ((prices[-1] - price_24h_ago) / price_24h_ago * 100) if price_24h_ago else 0

        return {
            "coin": coin_id,
            "name": COIN_NAMES.get(coin_id, coin_id),
            "current_price": prices[-1],
            "change_24h": round(change_24h, 2),
            "trend": trend,
            "recommendation": recommendation,
            "indicators": {
                "rsi_14": trend["rsi"],
                "sma_7": trend["sma_7"],
                "sma_25": trend["sma_25"],
                "ema_12": calc_ema(prices, 12),
                "ema_26": calc_ema(prices, 26)
            },
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": f"Analysis failed: {str(e)}"})


@app.get("/api/global")
async def get_global():
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.get(f"{COINGECKO_BASE}/global")
            data = res.json().get("data", {})

        return {
            "market_cap": data.get("total_market_cap", {}).get("usd", 0),
            "volume_24h": data.get("total_volume", {}).get("usd", 0),
            "btc_dominance": data.get("market_cap_percentage", {}).get("btc", 0),
            "active_coins": data.get("active_cryptocurrencies", 0)
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})


@app.get("/api/sentiment")
async def get_sentiment():
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.get("https://api.alternative.me/fng/")
            data = res.json()
        entry = data.get("data", [{}])[0]
        return {
            "value": int(entry.get("value", 0)),
            "classification": entry.get("value_classification", "N/A"),
            "label": _sentiment_label(int(entry.get("value", 50)))
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})


def _sentiment_label(val: int) -> str:
    if val <= 20:
        return "Extreme Fear"
    if val <= 40:
        return "Fear"
    if val <= 60:
        return "Neutral"
    if val <= 80:
        return "Greed"
    return "Extreme Greed"


@app.get("/")
async def root():
    return FileResponse(BASE_DIR / "index.html")


@app.get("/{path:path}")
async def serve_static(path: str):
    file_path = BASE_DIR / path
    if file_path.is_file():
        return FileResponse(file_path)
    return FileResponse(BASE_DIR / "index.html")
