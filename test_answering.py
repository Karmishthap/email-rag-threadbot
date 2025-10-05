import requests

BASE_URL = "http://localhost:8001"

# Start session
response = requests.post(f"{BASE_URL}/start_session", json={"thread_id": "b36fb47e"})
session_data = response.json()
session_id = session_data["session_id"]
print(f"Started session: {session_id}")

# Ask a question
response = requests.post(f"{BASE_URL}/ask", json={"session_id": session_id, "text": "What is the request from Steve Kean?"})
data = response.json()

print("Question: What is the request from Steve Kean?")
print("Rewrite:", data['rewrite'])
print("Answer with citations:")
print(data['answer'])
print("\nCitations list:", data['citations'])
