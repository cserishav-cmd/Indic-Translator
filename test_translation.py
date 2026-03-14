import requests
import json
import os
from dotenv import load_dotenv

load_dotenv()
key = os.getenv('SARVAM_API_KEY')

url = "https://api.sarvam.ai/translate"
headers = {"api-subscription-key": key, "Content-Type": "application/json"}

# Test 1: Minimal payload
payload = {
    "input": "This is a test document.",
    "source_language_code": "en-IN",
    "target_language_code": "hi-IN"
}

resp = requests.post(url, headers=headers, json=payload)
print("Response:", json.dumps(resp.json(), indent=2))
