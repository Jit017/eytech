from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Optional, Any
from datetime import datetime
import uuid
import re
import sqlite3
import json
import requests
import os

app = FastAPI()

# 1. CORS Setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. Database Setup
# 2. Database Setup
# We store it in the user's home dir to avoid triggering "Live Server" reloads when the file changes.
DB_FILE = os.path.expanduser("~/.finassist.db")

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    # Sessions table: stores state and temporary data
    c.execute('''CREATE TABLE IF NOT EXISTS sessions
                 (session_id TEXT PRIMARY KEY, state TEXT, data TEXT, updated_at TIMESTAMP)''')
    # Applications table: stores final application data
    c.execute('''CREATE TABLE IF NOT EXISTS applications
                 (app_id TEXT PRIMARY KEY, created_at TIMESTAMP, json_content TEXT)''')
    # Users table: stores admin credentials
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (username TEXT PRIMARY KEY, password_hash TEXT, token TEXT)''')
    
    # Default Admin (admin/admin123) - SHA256 hash
    # echo -n "admin123" | shasum -a 256 -> 240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9
    c.execute("SELECT * FROM users WHERE username='admin'")
    if not c.fetchone():
        c.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", 
                  ('admin', '240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9'))
        
    conn.commit()
    conn.close()

# Initialize DB on import (or startup)
init_db()

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

# 3. Models
class ChatRequest(BaseModel):
    sessionId: str
    userMessage: str

class ChatResponse(BaseModel):
    replyText: str
    state: str
    application: Optional[Dict[str, Any]] = None

# 4. LLM Service
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()

class LLMService:
    @staticmethod
    def get_reply(user_msg: str, state: str, data: Dict[str, Any]) -> str:
        # Context building
        context_str = f"Current State: {state}. Data Collected So Far: {json.dumps(data)}."
        
        system_prompt = f"""
        You are FinAssist, a professional and helpful AI Loan Officer.
        Your goal is to help the user complete their loan application.
        
        {context_str}
        
        Instructions:
        1. If the user asks a question, answer it briefly (under 40 words).
        2. If the user provides data that wasn't parsed strictly, acknowledge it and ask them to provide it in a clearer format (e.g., "digits only").
        3. Be polite and encouraging.
        4. Do NOT approve loans. Only the system can do that.
        """

        # 1. Try Groq (if configured)
        if LLM_PROVIDER == "groq" and GROQ_API_KEY:
            try:
                url = "https://api.groq.com/openai/v1/chat/completions"
                payload = {
                    "model": "llama3-8b-8192",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_msg}
                    ],
                    "temperature": 0.3
                }
                headers = {
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json"
                }
                response = requests.post(url, json=payload, headers=headers)
                if response.status_code == 200:
                    return response.json()['choices'][0]['message']['content']
                print(f"Groq Error: {response.text}")
            except Exception as e:
                print(f"Groq Exception: {e}")

        # 2. Try Gemini (Default or Fallback)
        if GEMINI_API_KEY:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"
            full_prompt = f"{system_prompt}\n\nUser: {user_msg}\nAI:"
            payload = {
                "contents": [{
                    "parts": [{"text": full_prompt}]
                }]
            }
            try:
                response = requests.post(url, json=payload, headers={"Content-Type": "application/json"})
                if response.status_code == 200:
                    result = response.json()
                    if 'candidates' in result and result['candidates']:
                         return result['candidates'][0]['content']['parts'][0]['text']
                print(f"Gemini Error: {response.text}")
            except Exception as e:
                print(f"Gemini Exception: {e}")
        
        return "I understood that, but I need a valid API Key (Gemini or Groq) in the .env file to answer."


# 5. Helper Logic (Parsing & Underwriting)
def parse_amount(text: str) -> Optional[int]:
    # Support '5L', '50k', '5 lakhs'
    clean = text.lower().replace(',', '')
    if 'l' in clean or 'lakh' in clean:
        match = re.search(r'(\d+\.?\d*)', clean)
        return int(float(match.group(1)) * 100000) if match else None
    if 'k' in clean:
        match = re.search(r'(\d+\.?\d*)', clean)
        return int(float(match.group(1)) * 1000) if match else None
        
    match = re.search(r'(\d{4,})', clean)
    return int(match.group(1)) if match else None

def parse_income(text: str) -> Optional[int]:
    return parse_amount(text) # Re-use smart parsing

def parse_score(text: str) -> Optional[int]:
    match = re.search(r'(\d{3})', text)
    return int(match.group(1)) if match else None

def parse_pan(text: str) -> Optional[str]:
    match = re.search(r'[A-Z]{5}[0-9]{4}[A-Z]', text, re.IGNORECASE)
    return match.group(0).upper() if match else None

def parse_dob(text: str) -> Optional[str]:
    # Support DD-MM-YYYY, DD/MM/YYYY, etc.
    match = re.search(r'\d{2}[-/]\d{2}[-/]\d{2,4}', text)
    return match.group(0) if match else None

def get_city(text: str) -> Optional[str]:
    cities = ['mumbai', 'delhi', 'bangalore', 'chennai', 'kolkata', 'pune', 'hyderabad', 'noida', 'gurgaon']
    for c in cities:
        if c in text.lower():
            return c.capitalize()
    return None

def get_conversational_reply(msg: str, state: str) -> Optional[str]:
    msg = msg.lower()
    greetings = ['hi', 'hello', 'hey', 'start', 'restart']
    if any(x in msg for x in greetings):
        if state == "collect_basic":
            return "Hello! 👋 I'm FinAssist. I can help you get a loan instantly. To start, how much money do you need?"
        else:
            return "Hello again! We are in the middle of your application. Please provide the requested detail so I can help you."
            
    if 'help' in msg or 'support' in msg:
        return "I am an automated assistant. \n1. Enter Loan Amount\n2. Enter Income\n3. Enter Credit Score\n4. KYC Details\nIf you are stuck, you can type 'restart' to begin again."
        
    if 'thank' in msg:
        return "You're welcome! Let me know if you need anything else."
        
    if 'bye' in msg:
        return "Goodbye! Have a great day."
        
    return None

def run_underwriting(data: Dict[str, Any]) -> Dict[str, Any]:
    income = data.get('income', 0)
    amount = data.get('amount', 0)
    score = data.get('score', 700)
    
    max_eligible = income * 20
    
    decision = "approved"
    reason = "Meets all criteria."
    
    if score < 650:
        decision = "rejected"
        reason = f"Credit score {score} is below 650."
    elif amount > 2 * max_eligible:
        decision = "rejected"
        reason = f"Loan amount ₹{amount} exceeds 2x eligibility (Max: ₹{max_eligible})."
    elif amount > max_eligible:
        decision = "conditional"
        reason = f"Loan amount ₹{amount} is high relative to income. Additional docs required."
    
    return {
        "decision": decision,
        "reason": reason,
        "maxEligible": max_eligible,
        "sanctionedAmount": amount if decision != "rejected" else 0,
        "roi": 10.99,
        "tenure": 36,
        "limit": max_eligible
    }

# 6. Endpoints
@app.post("/api/chat", response_model=ChatResponse)
def chat_endpoint(req: ChatRequest):
    sid = req.sessionId.strip()
    msg = req.userMessage.strip()
    
    conn = get_db_connection()
    c = conn.cursor()
    
    # 5.1 Load Session
    c.execute("SELECT * FROM sessions WHERE session_id = ?", (sid,))
    row = c.fetchone()
    
    if row:
        session = { "state": row['state'], "data": json.loads(row['data']) }
    else:
        session = { "state": "collect_basic", "data": {} }
    
    # Handle Global Commands
    if 'restart' in msg.lower():
        session = { "state": "collect_basic", "data": {} }
        
    state = session["state"]
    data = session["data"]
    
    reply = ""
    app_obj = None
    
    # 5.2 State Machine with LLM Fallback
    if state == "collect_basic":
        if 'amount' not in data:
             val = parse_amount(msg)
             if val:
                 data['amount'] = val
                 reply = f"Got it, loan amount ₹{val:,}. What is your monthly income?"
             else:
                 # Fallback to LLM
                 reply = LLMService.get_reply(msg, state, data)
                 if "API Key" in reply: # Simple fallback for no key
                     reply = "I didn't catch the amount. Please enter a number like '500000'."
                     
        elif 'income' not in data:
            val = parse_income(msg)
            if val:
                data['income'] = val
                reply = f"Income ₹{val:,} noted. What is your Credit Score?"
            else:
                 reply = LLMService.get_reply(msg, state, data)
                 if "API Key" in reply:
                     reply = "Please share your monthly income (e.g. '1 lakh')."

        elif 'score' not in data:
            val = parse_score(msg)
            if val:
                data['score'] = val
                session["state"] = "kyc"
                reply = f"Credit Score {val} noted. Moving to KYC. Please provide your PAN number."
            else:
                 reply = LLMService.get_reply(msg, state, data)
                 if "API Key" in reply:
                     reply = "Please share your Credit Score (e.g. 750)."
        else:
             session["state"] = "kyc"
             reply = "Please provide your PAN number."

    elif state == "kyc":
        if 'pan' not in data:
            val = parse_pan(msg)
            if val:
                data['pan'] = val
                reply = "PAN recorded. What is your Date of Birth (DD-MM-YYYY)?"
            else:
                 reply = LLMService.get_reply(msg, state, data)
                 if "API Key" in reply:
                     reply = "Please enter a valid PAN (e.g. ABCDE1234F)."

        elif 'dob' not in data:
            val = parse_dob(msg)
            if val:
                data['dob'] = val
                reply = "DOB recorded. Which city do you live in?"
            else:
                 reply = LLMService.get_reply(msg, state, data)
                 if "API Key" in reply:
                     reply = "Please enter DOB in DD-MM-YYYY format."

        elif 'city' not in data:
            val = get_city(msg)
            if val:
                data['city'] = val
                session["state"] = "underwriting"
                reply = f"City {val} recorded. Analyzing your profile..."
            else:
                 if len(msg) > 3 and not any(char.isdigit() for char in msg):
                     data['city'] = msg.title()
                     session["state"] = "underwriting"
                     reply = "City recorded. Checking eligibility..."
                 else:
                     reply = LLMService.get_reply(msg, state, data)
                     if "API Key" in reply:
                         reply = "Please mention your city."

    if session["state"] == "underwriting":
        result = run_underwriting(data)
        data.update(result)
        reply += f"\n\nDecision: {result['decision'].upper()}.\nReason: {result['reason']}"
        if result['decision'] == 'rejected':
             session["state"] = "sales"
             reply += "\n\nCurrently we cannot proceed."
        else:
             session["state"] = "sales"
             reply += f"\nMAX Eligible: ₹{result['maxEligible']}.\nGenerate sanction letter? (Yes/No)"

    elif state == "sales":
        if "yes" in msg.lower() or "ok" in msg.lower():
             session["state"] = "sanction"
             reply = "Generating your sanction letter... Success! <br><br>👉 <a href='sanction_letter_loan_status_page.html' class='text-accent font-bold hover:underline' target='_blank'>Click here to view your Sanction Letter</a>"
             new_app = {
                 "id": f"APP-{uuid.uuid4().hex[:8].upper()}",
                 "createdAt": datetime.now().isoformat(),
                 "applicantName": "Valued Customer",
                 "city": data.get('city'),
                 "amount": data.get('amount'),
                 "sanctionedAmount": data.get('sanctionedAmount'),
                 "creditScore": data.get('score'),
                 "decision": data.get('decision'),
                 "decisionReason": data.get('reason'),
                 "roi": data.get('roi'),
                 "tenure": data.get('tenure'),
                 "monthlyEMI": int(data.get('sanctionedAmount', 0) / 36) if data.get('decision') != 'rejected' else 0,
                 "processingFee": 5000
             }
             app_obj = new_app
             
             # Save Application
             c.execute("INSERT INTO applications (app_id, created_at, json_content) VALUES (?, ?, ?)",
                       (new_app['id'], new_app['createdAt'], json.dumps(new_app)))
        else:
             reply = "Let us know if you change your mind."

    elif state == "sanction":
        reply = "You already have a sanction letter generated."

    # 5.3 Save Session State
    c.execute('''INSERT INTO sessions (session_id, state, data, updated_at) 
                 VALUES (?, ?, ?, ?) 
                 ON CONFLICT(session_id) DO UPDATE SET 
                 state=excluded.state, 
                 data=excluded.data, 
                 updated_at=excluded.updated_at''',
              (sid, session['state'], json.dumps(session['data']), datetime.now()))
    
    conn.commit()
    conn.close()

    return ChatResponse(replyText=reply, state=session["state"], application=app_obj)

import hashlib

class LoginRequest(BaseModel):
    username: str
    password: str

@app.post("/api/login")
def login(req: LoginRequest):
    # Hash password
    hashed = hashlib.sha256(req.password.encode()).hexdigest()
    
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=? AND password_hash=?", (req.username, hashed))
    user = c.fetchone()
    
    if not user:
        conn.close()
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Generate Token
    token = str(uuid.uuid4())
    c.execute("UPDATE users SET token=? WHERE username=?", (token, req.username))
    conn.commit()
    conn.close()
    
    return {"token": token, "username": req.username}

from fastapi import Header

@app.get("/api/applications")
def get_all_applications(authorization: Optional[str] = Header(None)):
    # Verify Token
    if not authorization or not authorization.startswith("Bearer "):
         raise HTTPException(status_code=401, detail="Missing or invalid token")
    
    token = authorization.split(" ")[1]
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE token=?", (token,))
    if not c.fetchone():
        conn.close()
        raise HTTPException(status_code=401, detail="Unauthorized")

    c.execute("SELECT json_content FROM applications ORDER BY created_at DESC")
    rows = c.fetchall()
    conn.close()
    
    return [json.loads(r['json_content']) for r in rows]

@app.get("/api/applications/latest")
# Public endpoint for the user to see THEIR OWN status (in a real app, this would use session_id, but for prototype we leave it public or secure logic would require session lookup)
# Keeping public for Sanction Page to work without login (User side)
def get_latest_application():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT json_content FROM applications ORDER BY created_at DESC LIMIT 1")
    row = c.fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(status_code=404, detail="No applications found")
    
    return json.loads(row['json_content'])
