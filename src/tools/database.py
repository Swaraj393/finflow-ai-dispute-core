import requests
import os
import logging

logger = logging.getLogger(__name__)

def get_api_headers() -> dict:
    """Securely attaches the VIP badge to every API request."""
    return {
        "Authorization": f"Bearer {os.getenv('FINFLOW_API_KEY')}",
        "Content-Type": "application/json"
    }

def fetch_transaction_details(transaction_id: str) -> dict:
    """GET Request: Reads real transaction data from the server."""
    base_url = os.getenv("FINFLOW_API_BASE_URL")
    url = f"{base_url}/v1/transactions/{transaction_id}"
    
    try:
        response = requests.get(url, headers=get_api_headers(), timeout=5.0)
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 404:
            return {"error": "not_found", "message": "Transaction does not exist."}
        else:
            return {"error": "api_error", "message": f"Server returned {response.status_code}"}
    except requests.RequestException as e:
        logger.error(f"Network failure on fetch_transaction_details: {e}")
        return {"error": "network_timeout", "message": "Could not reach FinFlow servers."}

def get_merchant_history(merchant_id: str) -> dict:
    """GET Request: Fetches the live risk profile of a merchant."""
    base_url = os.getenv("FINFLOW_API_BASE_URL")
    url = f"{base_url}/v1/merchants/{merchant_id}/risk-profile"
    
    try:
        response = requests.get(url, headers=get_api_headers(), timeout=5.0)
        if response.status_code == 200:
            return response.json()
        else:
            return {"recent_disputes": 0, "risk_flag": "unknown", "error": "not_found"}
    except requests.RequestException:
        return {"recent_disputes": 0, "risk_flag": "unknown", "error": "network_timeout"}

def execute_refund(transaction_id: str, amount: float) -> bool:
    """POST Request: Sends an instruction to actually move money."""
    base_url = os.getenv("FINFLOW_API_BASE_URL")
    url = f"{base_url}/v1/payments/refund"
    
    payload = {
        "transaction_id": transaction_id,
        "amount": amount,
        "reason": "AI_DISPUTE_RESOLUTION"
    }
    
    try:
        response = requests.post(url, headers=get_api_headers(), json=payload, timeout=8.0)
        if response.status_code in [200, 201]:
            print(f"💰 [LIVE GATEWAY] Success! Refunded ${amount} for {transaction_id}")
            return True
        else:
            print(f"❌ [LIVE GATEWAY] Failed to refund. Server returned {response.status_code}")
            return False
    except requests.RequestException:
        print("❌ [LIVE GATEWAY] Network connection failed during refund execution.")
        return False