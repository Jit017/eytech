
import requests
import sqlite3
import os
import json

DB_FILE = os.path.expanduser("~/.finassist.db")
SESSION_ID = "test_upload_flow_session"

def setup_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    # Explicitly DELETE session to ensure it is created by the endpoint
    c.execute("DELETE FROM sessions WHERE session_id = ?", (SESSION_ID,))
    conn.commit()
    conn.close()
    print("DB Cleared (New Session Test).")

def create_dummy_image():
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGB', (800, 500), color=(255, 255, 255))
    d = ImageDraw.Draw(img)
    d.text((50,50), "PAN: ABCDE1234F", fill=(0,0,0))
    d.text((50,100), "DOB: 01-01-1990", fill=(0,0,0))
    img.save("backend/test_upload_flow.png")
    return open("backend/test_upload_flow.png", "rb")

def test_upload_prompt():
    url = "http://localhost:8000/api/upload"
    files = {'file': ('test_upload_flow.png', create_dummy_image(), 'image/png')}
    data = {'sessionId': SESSION_ID}
    
    try:
        r = requests.post(url, files=files, data=data)
        if r.status_code == 200:
            reply = r.json().get('reply', '')
            print(f"Reply Prompt: {reply}")
            
            if "enter the Loan Amount" in reply:
                print("SUCCESS: Prompt correctly asks for Amount.")
            elif "Which city" in reply:
                print("FAILURE: Still asking for City prematurely.")
            else:
                 print(f"UNKNOWN: {reply}")
        else:
            print(f"Error {r.status_code}: {r.text}")
    except Exception as e:
        print(f"Exception: {e}")

if __name__ == "__main__":
    setup_db()
    test_upload_prompt()
