import os
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path.home() / "voiceagent.env")

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

models = client.models.list()

for model in models.data:
    if "whisper" in model.id.lower():
        print(model.id)

print("Groq connected successfully!")