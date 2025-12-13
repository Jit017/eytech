
import requests
import os
from dotenv import load_dotenv
import json

load_dotenv()
key = os.getenv("GEMINI_API_KEY")
if not key:
    print("No API Key found")
    exit()

url = f"https://generativelanguage.googleapis.com/v1beta/models?key={key}"
try:
    r = requests.get(url)
    print(json.dumps(r.json(), indent=2))
except Exception as e:
    print(f"Error: {e}")
