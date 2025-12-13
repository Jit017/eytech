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
from dotenv import load_dotenv
load_dotenv()
from backend.gemini_vision import extract_data_with_gemini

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
    # Chat Messages table: stores real-time conversation history
    c.execute('''CREATE TABLE IF NOT EXISTS chat_messages
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, sender TEXT, message TEXT, timestamp TIMESTAMP)''')
    
    # Default Admin (admin/admin123) - SHA256 hash
    # echo -n "admin123" | shasum -a 256 -> 240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9
    c.execute("SELECT * FROM users WHERE username='admin'")
    if not c.fetchone():
        c.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", 
                  ('admin', '240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9'))
        
    c.execute('''CREATE TABLE IF NOT EXISTS settings
                 (key TEXT PRIMARY KEY, value TEXT)''')
    # Default Settings
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('interest_rate', '10.5')")
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('max_loan_cap', '5000000')")
    c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('auto_approval_score', '750')")
        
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
    # Normalize text
    clean = text.lower().replace(',', '')
    
    # Check for 'lakh', 'lac', 'lacs'
    if 'lakh' in clean or 'lac' in clean:
        match = re.search(r'(\d+\.?\d*)\s*(?:lakh|lac)', clean)
        if match:
            return int(float(match.group(1)) * 100000)
            
    # Check for 'k' (thousands) - ensure it's not part of a word like 'bank' if possible, 
    # but for now '50k' is common. We look for digits followed immediately by k
    match_k = re.search(r'(\d+\.?\d*)k', clean)
    if match_k:
        return int(float(match_k.group(1)) * 1000)

    # Check for 'cr' or 'crore'
    if 'cr' in clean or 'crore' in clean:
        match = re.search(r'(\d+\.?\d*)\s*(?:cr|crore)', clean)
        if match:
            return int(float(match.group(1)) * 10000000)
        
    # Fallback: Find the largest number in the string
    # We look for numbers that are likely amounts (e.g. > 1000)
    matches = re.findall(r'(\d+)', clean)
    if matches:
        # Filter for reasonable amounts (e.g. > 1000) or just take the longest/largest
        # "Personal loan 50000" -> ['50000']
        # "I need 5 lakhs" -> ['5'] (handled above)
        # "Loan 20000 for 2 years" -> ['20000', '2']
        
        # Get all integers
        ints = [int(m) for m in matches]
        # Return the largest one, assuming it's the amount
        return max(ints)
        
    return None

def parse_income(text: str) -> Optional[int]:
    return parse_amount(text) # Re-use smart parsing

def parse_score(text: str) -> Optional[int]:
    match = re.search(r'(\d{3})', text)
    return int(match.group(1)) if match else None

def parse_pan(text: str) -> Optional[str]:
    # Voice input normalization
    clean = text.lower()
    clean = clean.replace('capital', '') # Remove "capital" spoken instruction
    clean = clean.replace(' ', '')       # Remove spaces (e.g. "A B C D")
    clean = clean.replace('-', '')       # Remove dashes
    
    match = re.search(r'[a-z]{5}[0-9]{4}[a-z]', clean)
    return match.group(0).upper() if match else None

def parse_dob(text: str) -> Optional[str]:
    # Voice input normalization
    clean = text.lower()
    clean = clean.replace('dash', '-').replace('slash', '-').replace('hyphen', '-')
    clean = clean.replace(' ', '-') # Replace spaces with dashes (e.g. "30 03 2004" -> "30-03-2004")
    
    # 1. Standard DD-MM-YYYY or DD/MM/YYYY
    match = re.search(r'(\d{2})[-/](\d{2})[-/](\d{4})', clean)
    if match:
        return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
        
    # 2. Concatenated DDMMYYYY (e.g. "30032004")
    match_concat = re.search(r'(\d{2})(\d{2})(\d{4})', clean.replace('-', ''))
    if match_concat:
        return f"{match_concat.group(1)}-{match_concat.group(2)}-{match_concat.group(3)}"

    return None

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
    
    decision = "pending"
    reason = "Application under review by loan officer."
    
    advisory_plan = ""
    
    if score < 650:
        decision = "rejected"
        reason = f"Credit score {score} is below 650."
        advisory_plan = (
            "📉 **Path to Approval (6-Month Plan):**\n"
            "1. **Pay Credit Card Bills:** Reduce your credit utilization to below 30%.\n"
            "2. **No New Loans:** Do not apply for any new loans for 3 months.\n"
            "3. **Check Report:** Download your credit report and dispute any errors.\n"
            "👉 *Projected Score in 6 months: 720+*"
        )
    elif amount > 2 * max_eligible:
        decision = "rejected"
        reason = f"Loan amount ₹{amount} exceeds 2x eligibility (Max: ₹{max_eligible})."
        advisory_plan = (
            "📉 **Path to Approval:**\n"
            "1. **Reduce Amount:** Try applying for a lower amount (e.g., ₹{max_eligible}).\n"
            "2. **Add Co-Applicant:** Adding a family member with income can boost eligibility.\n"
            "3. **Longer Tenure:** Opt for a longer tenure to reduce EMI burden."
        )
    elif amount > max_eligible:
        decision = "conditional"
        reason = f"Loan amount ₹{amount} is high relative to income. Additional docs required."
    
    return {
        "decision": decision,
        "reason": reason,
        "advisory_plan": advisory_plan,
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
    
    # Save User Message
    c.execute("INSERT INTO chat_messages (session_id, sender, message, timestamp) VALUES (?, ?, ?, ?)",
              (sid, "user", msg, datetime.now()))
    conn.commit()
    
    # 5.1 Load Session
    c.execute("SELECT * FROM sessions WHERE session_id = ?", (sid,))
    row = c.fetchone()
    
    if row:
        session = { "state": row['state'], "data": json.loads(row['data']) }
    else:
        # Start with collecting name
        session = { "state": "collect_name", "data": {} }
    
    # Handle Global Commands
    reset_keywords = ['restart', 'new app', 'start over', 'personal loan', 'home loan', 'business loan', 'check eligibility', 'hi', 'hello', 'hey']
    if any(k in msg.lower() for k in reset_keywords):
        session = { "state": "collect_name", "data": {} }
        
    state = session["state"]
    data = session["data"]

    # Global Guard: Force Name Collection if missing (unless already collecting it)
    if 'name' not in data and state != "collect_name":
        session['state'] = "collect_name"
        state = "collect_name"
    
    reply = ""
    app_obj = None
    
    # 5.2 State Machine
    if state == "collect_name":
        if 'name' not in data:
            # Blacklist common command words to prevent "Nice to meet you, Personal!"
            invalid_names = ['personal', 'home', 'business', 'loan', 'check', 'eligibility', 'start', 'restart', 'admin', 'help', 'hi', 'hello', 'hey']
            clean_msg = msg.lower().strip()
            
            if clean_msg in invalid_names or "loan" in clean_msg:
                 reply = f"I can definitely help with that! But first, may I know your full name? (e.g. 'Rahul Sharma')"
            elif len(msg.split()) > 0 and not any(char.isdigit() for char in msg):
                 data['name'] = msg.title()
                 session['state'] = "collect_basic"
                 reply = f"Nice to meet you, {data['name']}! How much loan amount are you looking for?"
            else:
                 reply = "Please enter a valid name (letters only)."
        else:
             session['state'] = "collect_basic" # Auto transition if name exists
             
    elif state == "collect_basic":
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
                
                # Dynamic next step check
                if 'pan' not in data:
                    reply = f"Credit Score {val} noted. Moving to KYC. Please provide your PAN number."
                elif 'dob' not in data:
                    reply = f"Credit Score {val} noted. PAN is already on file. What is your Date of Birth (DD-MM-YYYY)?"
                elif 'city' not in data:
                     reply = f"Credit Score {val} noted. Details verified. Which city do you live in?"
                else:
                     session["state"] = "underwriting"
                     reply = f"Credit Score {val} noted. All Details verified. Checking eligibility..."
            else:
                 reply = LLMService.get_reply(msg, state, data)
                 if "API Key" in reply:
                     reply = "Please share your Credit Score (e.g. 750)."
        else:
             session["state"] = "kyc"
             # Dynamic check for "else" case too
             if 'pan' not in data:
                 reply = "Please provide your PAN number."
             elif 'dob' not in data:
                 reply = "Please provide your Date of Birth."
             elif 'city' not in data:
                 reply = "Please provide your City."
             else:
                 session["state"] = "underwriting"
                 reply = "Profile complete. Checking eligibility..."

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
             if result.get('advisory_plan'):
                 reply += f"\n\n{result['advisory_plan']}"
        else:
             session["state"] = "sales"
             reply += f"\nMAX Eligible: ₹{result['maxEligible']}.\nGenerate sanction letter? (Yes/No)"

    elif state == "sales":
        if "yes" in msg.lower() or "ok" in msg.lower():
             session["state"] = "sanction"
             reply = "Application Submitted for Approval! 📝<br><br>Your application is currently under review. 👉 <a href='sanction_letter_loan_status_page.html' class='text-accent font-bold hover:underline' target='_blank'>Click here to check status</a>"
             new_app = {
                 "id": f"APP-{uuid.uuid4().hex[:8].upper()}",
                 "createdAt": datetime.now().isoformat(),
                 "applicantName": data.get('name', 'Valued Customer'),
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
                 data=excluded.data,                  updated_at=excluded.updated_at''',
              (sid, session['state'], json.dumps(session['data']), datetime.now()))
    
    # Save Bot Reply
    c.execute("INSERT INTO chat_messages (session_id, sender, message, timestamp) VALUES (?, ?, ?, ?)",
              (sid, "bot", reply, datetime.now()))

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

from fastapi import UploadFile, File, Form

@app.post("/api/upload")
async def upload_document(
    file: UploadFile = File(...),
    sessionId: str = Form(...)
):
    try:
        print(f"DEBUG: Receiving upload. Filename: {file.filename}, Content-Type: {file.content_type}")
    
        # Simulate OCR Delay
        extracted_pan = None
        extracted_name = "Valued Customer"
        extracted_dob = None
        extracted_data = None
        last_error = "Unknown Error"
        
        # Check file type
        content_type = file.content_type
        filename = file.filename.lower()
        file_bytes = await file.read()
        
        # 2. Call Gemini Vision
        print(f"DEBUG: Sending {filename} to Gemini Vision...")
        try:
            # import asyncio
            # extracted_data = await asyncio.to_thread(extract_data_with_gemini, file_bytes, content_type)
            extracted_data = extract_data_with_gemini(file_bytes, content_type)
            extracted_pan = extracted_data.get("pan")
            extracted_dob = extracted_data.get("dob")
            extracted_name = extracted_data.get("name")
            
            if not extracted_name:
                extracted_name = "Valued Customer"
                
            last_error = f"Extraction successful. Res: {extracted_data}"
                
        except Exception as e:
            print(f"Gemini Extraction Error: {e}")
            last_error = str(e) 
            # ...



        # 3. Validation - If no PAN found, return error
        # 3. Validation - If no PAN found, return error
        if not extracted_pan:
            return {
                "message": "Extraction failed",
                "reply": f"❌ **Extraction Failed**\n\nError: {last_error}\n\nI could not find a valid PAN number.\nRaw: {extracted_data if 'extracted_data' in locals() else 'None'}"
            }
        
        reply_suffix = ""
        
        conn = get_db_connection()
        c = conn.cursor()
        
        # Update Session
        c.execute("SELECT * FROM sessions WHERE session_id = ?", (sessionId,))
        row = c.fetchone()
        
        session = {'data': {}, 'state': 'unknown'}
        
        if row:
            session = { "state": row['state'], "data": json.loads(row['data']) }
            
            # Auto-fill data from "OCR"
            session['data']['pan'] = extracted_pan
            session['data']['dob'] = extracted_dob
            # If we are in KYC state, move forward
            if session['state'] == 'kyc':
                 if 'city' not in session['data']:
                     pass 
                 else:
                     session['state'] = 'underwriting'
                     
            # Save back
            c.execute("UPDATE sessions SET data = ?, updated_at = ? WHERE session_id = ?", 
                      (json.dumps(session['data']), datetime.now(), sessionId))
        else:
            # New Session: Create it
            session = { "state": "collect_basic", "data": { 
                "pan": extracted_pan,
                "dob": extracted_dob 
            }}
            c.execute("INSERT INTO sessions (session_id, state, data, updated_at) VALUES (?, ?, ?, ?)",
                      (sessionId, session['state'], json.dumps(session['data']), datetime.now()))
            
        conn.commit()
        
        conn.commit()
        conn.close()

        # Determine next step prompt
        next_step_prompt = "Is this correct?"
        
        if extracted_pan and extracted_dob:
            # Check what's missing based on state
            if session['state'] == 'collect_basic':
                 if 'amount' not in session['data']:
                     next_step_prompt = "Details verified. ✅\n\n**Next Step:** Please enter the Loan Amount you need."
                 elif 'income' not in session['data']:
                     next_step_prompt = "Details verified. ✅\n\n**Next Step:** What is your monthly income?"
                 elif 'score' not in session['data']:
                     next_step_prompt = "Details verified. ✅\n\n**Next Step:** What is your Credit Score?"
                 else:
                     next_step_prompt = "Details verified. ✅\n\n**Next Step:** Which city do you currently live in?"
            
            elif session['state'] == 'kyc':
                if 'city' not in session['data']:
                    next_step_prompt = "Details verified. ✅\n\n**Next Step:** Which city do you currently live in?"
                else:
                    next_step_prompt = "Details verified. Checking eligibility..."
                    
            elif session['state'] == 'underwriting':
                next_step_prompt = "Details verified. Analyzing your eligibility now..."

        return {
            "message": "Document processed successfully",
            "extracted": {
                "pan": extracted_pan,
                "name": extracted_name,
                "dob": extracted_dob
            },
            "reply": f"✅ **Document Uploaded!**\n\nI've extracted the following details from your {file.filename}:\n- **PAN:** {extracted_pan}\n- **Name:** {extracted_name}\n- **DOB:** {extracted_dob}\n\n{next_step_prompt}"
        }

    except Exception as server_err:
        print(f"CRITICAL ERROR: {server_err}")
        with open("backend/server_error.log", "w") as f:
            f.write(f"Error: {server_err}\n")
            traceback.print_exc(file=f)
        traceback.print_exc()
        return {
            "message": "Server Error",
            "reply": f"❌ **Internal Server Error**\n\nAn error occurred while processing: {str(server_err)}"
        }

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

@app.post("/api/applications/{app_id}/approve")
def approve_application(app_id: str, authorization: Optional[str] = Header(None)):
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

    # Update Logic
    c.execute("SELECT json_content FROM applications WHERE app_id=?", (app_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Application not found")
        
    app_data = json.loads(row['json_content'])
    app_data['decision'] = 'approved'
    app_data['status'] = 'approved'
    app_data['sanctionedAmount'] = app_data.get('amount') # Ensure sanctioned amount is set
    
    c.execute("UPDATE applications SET json_content = ? WHERE app_id = ?", (json.dumps(app_data), app_id))
    conn.commit()
    conn.close()
    
    return {"message": "Approved", "application": app_data}

@app.get("/api/sessions")
def get_all_sessions(authorization: Optional[str] = Header(None)):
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

    c.execute("SELECT * FROM sessions ORDER BY updated_at DESC")
    rows = c.fetchall()
    conn.close()
    
    sessions = []
    for r in rows:
        data = json.loads(r['data'])
        sessions.append({
            "session_id": r['session_id'],
            "state": r['state'],
            "updated_at": r['updated_at'],
            "customer_name": data.get('name', 'Unknown User'),
            "amount": data.get('amount')
        })
    return sessions

class SettingsUpdate(BaseModel):
    interest_rate: str
    max_loan_cap: str
    auto_approval_score: str
    notifications_email: bool
    notifications_sms: bool

@app.get("/api/settings")
def get_settings():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT key, value FROM settings")
    rows = c.fetchall()
    conn.close()
    
    settings = {
        "interest_rate": "10.5",
        "max_loan_cap": "5000000",
        "auto_approval_score": "750",
        "notifications_email": "true",
        "notifications_sms": "false"
    }
    
    for r in rows:
        settings[r['key']] = r['value']
        
    return settings

@app.post("/api/settings")
def update_settings(settings: SettingsUpdate):
    conn = get_db_connection()
    c = conn.cursor()
    
    updates = [
        ('interest_rate', settings.interest_rate),
        ('max_loan_cap', settings.max_loan_cap),
        ('auto_approval_score', settings.auto_approval_score),
        ('notifications_email', str(settings.notifications_email).lower()),
        ('notifications_sms', str(settings.notifications_sms).lower())
    ]
    
    c.executemany("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", updates)
    conn.commit()
    conn.close()
    
    return {"message": "Settings updated successfully"}

@app.get("/api/sessions/{session_id}/messages")
def get_session_messages(session_id: str, authorization: Optional[str] = Header(None)):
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

    c.execute("SELECT * FROM chat_messages WHERE session_id=? ORDER BY id ASC", (session_id,))
    rows = c.fetchall()
    conn.close()
    
    return [{"sender": r['sender'], "message": r['message'], "timestamp": r['timestamp']} for r in rows]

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
