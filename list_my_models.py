import google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

print("=" * 60)
print("YOUR AVAILABLE MODELS")
print("=" * 60)
print()

for m in genai.list_models():
    if 'generateContent' in m.supported_generation_methods:
        print(f"✅ {m.name}")
        print(f"   Description: {m.description}")
        print()

print("=" * 60)
print("Copy one of the model names above (like 'models/gemini-pro')")
print("=" * 60)