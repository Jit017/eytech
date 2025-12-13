
from PIL import Image, ImageDraw, ImageFont
import os

def create_valid_test_image():
    # Create white image
    img = Image.new('RGB', (800, 400), color = 'white')
    d = ImageDraw.Draw(img)
    
    # Add text
    text = "INCOME TAX DEPARTMENT\n\nPERMANENT ACCOUNT NUMBER\n\nABCDE1234F\n\nName\nJOHN DOE\n\nDate of Birth\n01-01-1990"
    
    # Use default font
    d.text((50,50), text, fill=(0,0,0))
    
    img.save("valid_test.png")
    print("Created valid_test.png")

if __name__ == "__main__":
    create_valid_test_image()
