import requests
import json

BASE_URL = "http://localhost:8001"

# Start session
response = requests.post(f"{BASE_URL}/start_session", json={"thread_id": "b36fb47e"})
session_data = response.json()
session_id = session_data["session_id"]
print(f"Started session: {session_id}")

questions = [
    "What is the request from Steve Kean?",
    "What's in that document?",
    "Who sent the email?",
    "When was it sent?",
    "How much is mentioned?",
    "Summarize the conversation so far.",
    "What was the first question?"
]

for i, q in enumerate(questions):
    try:
        response = requests.post(f"{BASE_URL}/ask", json={"session_id": session_id, "text": q}, timeout=30)
        if response.status_code == 200:
            data = response.json()
            print(f"\nQuestion {i+1}: {q}")
            print(f"Rewrite: {data['rewrite']}")
            print(f"Answer preview: {data['answer'][:100]}...")
        else:
            print(f"\nQuestion {i+1}: {q} - Status: {response.status_code}")
    except Exception as e:
        print(f"\nQuestion {i+1}: {q} - Error: {e}")

print("\nTesting entity extraction and memory persistence.")
