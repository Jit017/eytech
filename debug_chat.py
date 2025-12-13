import requests
import json

url = "http://localhost:8000/api/chat"
payload = {
    "sessionId": "debug-session-123",
    "userMessage": "what is emi?"
}

try:
    print(f"Sending request to {url}...")
    response = requests.post(url, json=payload, timeout=30)
    print(f"Status Code: {response.status_code}")
    print(f"Response Body: {response.text}")
except Exception as e:
    print(f"Request Failed: {e}")
