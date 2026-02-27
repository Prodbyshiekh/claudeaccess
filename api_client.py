import requests
from config import DEXSCREENER_API_URL, PUMPFUN_API_URL, BUBBLEMAPS_API_URL, RUGCHECKXYZ_API_URL, GETMONI_API_URL

def fetch_all_pairs_data():
    try:
        response = requests.get(DEXSCREENER_API_URL)
        response.raise_for_status()
        return response.json()["pairs"]
    except Exception as e:
        print(f"Failed to fetch all pairs: {e}")
        return []

def fetch_new_pumpfun_tokens():
    try:
        response = requests.get(PUMPFUN_API_URL)
        response.raise_for_status()
        return response.json()["tokens"]
    except Exception as e:
        print(f"Failed to fetch pumpfun tokens: {e}")
        return []

def fetch_bubblemaps_cluster(pair_address):
    try:
        response = requests.get(f"{BUBBLEMAPS_API_URL}/{pair_address}")
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"Failed to fetch cluster data for {pair_address}: {e}")
        return {}

def audit_contract(pair_address):
    try:
        response = requests.get(f"{RUGCHECKXYZ_API_URL}/{pair_address}")
        response.raise_for_status()
        return response.json().get("auditResult", "UNKNOWN")
    except Exception as e:
        print(f"Failed to audit contract for {pair_address}: {e}")
        return "ERROR"

def fetch_moni_score(pair_address):
    try:
        response = requests.get(f"{GETMONI_API_URL}/{pair_address}")
        response.raise_for_status()
        return response.json().get("moniScore", 0.0)
    except Exception as e:
        print(f"Failed to fetch moni score for {pair_address}: {e}")
        return 0.0

def fetch_social_metadata(pair_address):
    try:
        response = requests.get(f"{DEXSCREENER_API_URL}/{pair_address}")
        response.raise_for_status()
        return response.json().get("socialLinks", {"twitter": None, "telegram": None})
    except Exception as e:
        print(f"Failed to fetch social metadata for {pair_address}: {e}")
        return {"twitter": None, "telegram": None}
