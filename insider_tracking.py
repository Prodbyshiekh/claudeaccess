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
