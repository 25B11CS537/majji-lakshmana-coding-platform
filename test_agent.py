import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai

load_dotenv(Path.home() / "voiceagent.env")

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

def create_task(task: str) -> str:
    """Create and save a new task."""
    with open("tasks.txt", "a", encoding="utf-8") as file:
        file.write(task + "\n")

    return f"Task successfully created: {task}"

chat = client.chats.create(
    model="gemini-3.5-flash-lite",
    config={"tools": [create_task]}
)

command = input("Enter your command: ")
response = chat.send_message(command)

print("AI:", response.text)