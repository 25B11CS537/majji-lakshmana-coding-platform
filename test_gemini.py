import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai

load_dotenv(Path.home() / "voiceagent.env")

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

for model in client.models.list():
    print(model.name)

print("Gemini connected successfully!")