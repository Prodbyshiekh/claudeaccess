import requests
import logging
from config import GMGN_TRADING_API_URL, GMGN_API_KEY, SLIPPAGE_TOLERANCE

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')

def execute_trade(pair_address, action, amount, order_type="market", price=None):
    headers = {"Authorization": f"Bearer {GMGN_API_KEY}"}
    payload = {
        "pair_address": pair_address,
        "action": action,  # "buy" or "sell"
        "amount": amount,
        "order_type": order_type,
        "slippage": SLIPPAGE_TOLERANCE,
        "price": price
    }
    try:
        response = requests.post(GMGN_TRADING_API_URL, json=payload, headers=headers)
        response.raise_for_status()
        result = response.json()
        logging.info(f"Executed {action.upper()} on {pair_address} | Order ID: {result.get('order_id')} | Status: {result.get('status')}")
        return result
    except Exception as e:
        logging.error(f"Trade execution failed for {pair_address}: {e}")
        return {"status": "error", "reason": str(e)}

