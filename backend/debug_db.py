import sqlite3
import os

DB_FILE = os.path.expanduser("~/.finassist.db")

try:
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    print("\n--- Chat Messages ---")
    try:
        c.execute("SELECT * FROM chat_messages WHERE session_id='CHAT_TEST_c9c4b62f'")
        rows = c.fetchall()
        print(f"Count: {len(rows)}")
        for r in rows:
            print(r)
    except Exception as e:
        print(f"Error reading chat_messages: {e}")
        
    conn.close()

except Exception as e:
    print(e)
