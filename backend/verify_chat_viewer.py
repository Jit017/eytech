import urllib.request
import urllib.parse
import json
import uuid
import time

BASE_URL = "http://localhost:8000/api"
SESSION_ID = f"CHAT_TEST_{uuid.uuid4().hex[:8]}"

def print_step(msg):
    print(f"\n[STEP] {msg}")

def send_chat(msg, sid=SESSION_ID):
    data = json.dumps({"sessionId": sid, "userMessage": msg}).encode('utf-8')
    req = urllib.request.Request(f"{BASE_URL}/chat", data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)

def login_admin():
    data = json.dumps({"username": "admin", "password": "admin123"}).encode('utf-8')
    req = urllib.request.Request(f"{BASE_URL}/login", data=data, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)['token']

def get_messages(session_id, token):
    req = urllib.request.Request(
        f"{BASE_URL}/sessions/{session_id}/messages", 
        headers={'Authorization': f"Bearer {token}"}
    )
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)

try:
    print(f"SESSION_ID: {SESSION_ID}")
    
    # 1. User Message 1
    print(f"Sending 1: Hi...")
    send_chat("Hi, looking for a loan")
    
    time.sleep(1) 
    
    # 2. User Message 2
    print(f"Sending 2: 500000")
    send_chat("500000")
    
    # 3. Verify
    token = login_admin()
    
    print_step(f"Fetching Messages...")
    messages = get_messages(SESSION_ID, token)
    
    print(f"RAW JSON Length: {len(messages)}")
    print(json.dumps(messages, indent=2))
    
    if len(messages) != 4:
        print("FAIL: Expected 4 messages")
        exit(1)
    else:
        print("SUCCESS: 4 messages found")

except Exception as e:
    print(f"\nERROR: {e}")
    exit(1)
