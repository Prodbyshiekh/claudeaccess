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
