
import requests
import io
from PIL import Image, ImageDraw, ImageFont

def create_image():
    # Create white image
    img = Image.new('RGB', (800, 400), color = 'white')
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 40)
    except:
        font = ImageFont.load_default()
        
    # Add text
    d.text((50,50), "INCOME TAX DEPARTMENT", fill=(0,0,0), font=font)
    d.text((50,100), "PERMANENT ACCOUNT NUMBER", fill=(0,0,0), font=font)
    d.text((50,150), "ABCDE1234F", fill=(0,0,0), font=font)
    d.text((50,200), "Date of Birth", fill=(0,0,0), font=font)
    d.text((50,250), "01-01-1990", fill=(0,0,0), font=font)
    
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format='PNG')
    img_byte_arr.seek(0)
    return img_byte_arr

def test_upload():
    url = "http://localhost:8000/api/upload"
    # img_data = create_image()
    
    files = {'file': ('real_test_pan.png', open('backend/real_test_pan.png', 'rb'), 'image/png')}
    data = {'sessionId': 'test_debug_session'}
    
    try:
        print("Uploading test image...")
        r = requests.post(url, files=files, data=data)
        
        with open("backend/verification_result.txt", "w", encoding="utf-8") as f:
            f.write(f"Status Code: {r.status_code}\n")
            try:
                reply = r.json().get('reply')
                f.write(f"Response Reply: {reply}\n")
            except:
                f.write(f"Response Raw: {r.text}\n")
                
        print("Result written to backend/verification_result.txt")
        
    except Exception as e:
        print(f"Request Error: {e}")
        with open("backend/verification_result.txt", "w", encoding="utf-8") as f:
            f.write(f"Error: {e}")

if __name__ == "__main__":
    test_upload()
