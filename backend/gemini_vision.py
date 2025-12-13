
import os
import requests
import json
import base64

def extract_data_with_gemini(file_bytes: bytes, mime_type: str) -> dict:
    """
    Sends file (image/pdf) to Gemini 1.5 Flash for extraction.
    Returns a dictionary with keys: pan, dob, name.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise Exception("GEMINI_API_KEY not found in environment variables.")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent?key={api_key}"

    # Encode file to base64
    b64_data = base64.b64encode(file_bytes).decode('utf-8')

    prompt_text = """
    Analyze this document image/PDF. Extract the following details specifically:
    1. PAN Number (Permanent Account Number) - Format: 5 letters, 4 digits, 1 letter.
    2. Date of Birth (DOB) - Format: DD-MM-YYYY.
    3. Full Name.

    Return the result strictly as a valid JSON object with keys: "pan", "dob", "name".
    If a field is not found, set it to null.
    Do not add markdown formatting ```json ... ```, just return the raw JSON string.
    """

    payload = {
        "contents": [{
            "parts": [
                {"text": prompt_text},
                {
                    "inline_data": {
                        "mime_type": mime_type,
                        "data": b64_data
                    }
                }
            ]
        }]
    }

    headers = {"Content-Type": "application/json"}

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        response.raise_for_status()
        
        result = response.json()
        
        # Parse Response
        if 'candidates' in result and result['candidates']:
            content_text = result['candidates'][0]['content']['parts'][0]['text']
            
            # Clean markdown if present
            content_text = content_text.replace("```json", "").replace("```", "").strip()
            
            data = json.loads(content_text)
            return {
                "pan": data.get("pan"),
                "dob": data.get("dob"),
                "name": data.get("name")
            }
            
        else:
             raise Exception("No candidates returned from Gemini.")

    except Exception as e:
        print(f"Gemini Vision Error: {e}")
        # Return empty/null to signal failure to the caller, or re-raise
        # Re-raising allows main.py to catch it and show the error message
        raise e
