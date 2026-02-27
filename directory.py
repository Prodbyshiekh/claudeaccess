# Directory structure:
#
# project/
# ├── config.py
# ├── api_client.py
# ├── data_storage.py
# ├── chart_engine.py
# ├── trading_api.py
# ├── insider_tracking.py
# ├── telegram_control.py
# └── main.py

# ----------------------
# config.py
# ----------------------
DEXSCREENER_API_URL = "https://api.dexscreener.com/latest/dex/pairs"
PUMPFUN_API_URL = "https://api.pumpfun.io/latest/tokens/new"
BUBBLEMAPS_API_URL = "https://api.bubblemaps.io/latest/token/cluster"
RUGCHECKXYZ_API_URL = "https://api.rugcheckxyz.io/latest/contract/audit"
GETMONI_API_URL = "https://api.getmoni.io/v1/token/score"
GMGN_TRADING_API_URL = "https://api.gmgn.io/trade"
GMGN_INSIDER_TRACKING_API_URL = "https://api.gmgn.io/insider/activity"
GMGN_API_KEY = "your_gmgn_api_key_here"
POLL_INTERVAL_SECONDS = 30
DATABASE_URI = "sqlite:///dexscreener_data.db"
MAX_VOLUME_24H_USD = 1_000_000
MAX_PAIR_AGE_HOURS = 48
MIN_HOLDER_COUNT = 10_000
CLUSTER_RISK_THRESHOLD = 0.8
MONI_SCORE_THRESHOLD = 70
RSI_PERIOD = 14
EMA_PERIOD = 20
BOLLINGER_PERIOD = 20
SLIPPAGE_TOLERANCE = 0.01
INSIDER_ALERT_THRESHOLD = 100_000
TELEGRAM_TOKEN = "your_telegram_token_here"
TELEGRAM_AUTH_USERS = [123456789]

# ----------------------
# insider_tracking.py
# ----------------------
import requests
from config import GMGN_INSIDER_TRACKING_API_URL, GMGN_API_KEY, INSIDER_ALERT_THRESHOLD

def fetch_insider_activity():
    headers = {"Authorization": f"Bearer {GMGN_API_KEY}"}
    response = requests.get(GMGN_INSIDER_TRACKING_API_URL, headers=headers)
    response.raise_for_status()
    return response.json()

def log_insider_activity(activity):
    for tx in activity.get('transactions', []):
        if abs(tx['amount_usd']) >= INSIDER_ALERT_THRESHOLD:
            print(f"Insider alert: Wallet {tx['wallet']} moved ${tx['amount_usd']} on token {tx['pair_address']} at {tx['timestamp']}")

# ----------------------
# main.py
# ----------------------
import time
import threading
from api_client import fetch_all_pairs_data, fetch_new_pumpfun_tokens, fetch_bubblemaps_cluster, audit_contract, fetch_moni_score, fetch_social_metadata
from data_storage import store_discovered_token
from chart_engine import calculate_rsi, calculate_ema, calculate_bollinger_bands, categorize_market_behavior
from trading_api import execute_trade
from insider_tracking import fetch_insider_activity, log_insider_activity
from telegram_control import AUTO_MODE, run_telegram_bot
from config import *
from datetime import datetime
import pandas as pd
import numpy as np

def main():
    while True:
        try:
            if not AUTO_MODE["enabled"]:
                print("[INFO] Auto mode is OFF. Waiting...")
                time.sleep(POLL_INTERVAL_SECONDS)
                continue

            log_insider_activity(fetch_insider_activity())
            now = datetime.utcnow()

            for pair in fetch_all_pairs_data() + fetch_new_pumpfun_tokens():
                pair_created_at = datetime.fromtimestamp(pair["pairCreatedAt"] / 1000)
                pair_age_hours = (now - pair_created_at).total_seconds() / 3600
                holder_count = int(pair.get("holders", 0))

                if (pair["volume"]["h24"] <= MAX_VOLUME_24H_USD and
                    pair_age_hours <= MAX_PAIR_AGE_HOURS and
                    holder_count >= MIN_HOLDER_COUNT):

                    audit_result = audit_contract(pair["pairAddress"])
                    if audit_result != "GOOD":
                        continue

                    cluster_data = fetch_bubblemaps_cluster(pair["pairAddress"])
                    risk_score = cluster_data.get("riskScore", 0.0)
                    safety_flag = risk_score >= CLUSTER_RISK_THRESHOLD

                    moni_score = fetch_moni_score(pair["pairAddress"])
                    if moni_score < MONI_SCORE_THRESHOLD:
                        continue

                    social_links = fetch_social_metadata(pair["pairAddress"])
                    social_links_valid = bool(social_links.get("twitter") or social_links.get("telegram"))

                    prices = pd.Series([float(pair["priceUsd"]) for _ in range(BOLLINGER_PERIOD + 1)])
                    rsi = calculate_rsi(prices, RSI_PERIOD)
                    ema = calculate_ema(prices, EMA_PERIOD)
                    ema_slope = np.polyfit(range(len(ema)), ema, 1)[0]
                    upper_band, lower_band = calculate_bollinger_bands(prices, BOLLINGER_PERIOD)
                    market_behavior = categorize_market_behavior(rsi, ema_slope, prices.iloc[-1], upper_band, lower_band)

                    store_discovered_token(pair, is_pumpfun="pumpfun" in pair, cluster_risk_score=risk_score, safety_flag=safety_flag,
                                           audit_result=audit_result, moni_score=moni_score, social_links_valid=social_links_valid)

                    if market_behavior == "bullish":
                        execute_trade(pair["pairAddress"], "buy", amount=100)
                    elif market_behavior == "bearish":
                        execute_trade(pair["pairAddress"], "sell", amount=100)

                    print(f"Token {pair['pairAddress']} stored as {market_behavior}")

        except Exception as e:
            print(f"Error: {e}")

        time.sleep(POLL_INTERVAL_SECONDS)

if __name__ == "__main__":
    threading.Thread(target=run_telegram_bot, daemon=True).start()
    main()
