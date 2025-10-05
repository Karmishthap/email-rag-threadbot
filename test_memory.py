import requests
import json

BASE_URL = "http://localhost:8001"

# Start session
response = requests.post(f"{BASE_URL}/start_session", json={"thread_id": "b36fb47e"})
session_data = response.json()
session_id = session_data["session_id"]
print(f"Started session: {session_id}")

# Ask first question
response = requests.post(f"{BASE_URL}/ask", json={"session_id": session_id, "text": "What is the request from Steve Kean?"})
data = response.json()
print("First question:")
print(f"Rewrite: {data['rewrite']}")
print(f"Answer: {data['answer'][:200]}...")
print(f"Citations: {data['citations']}")

# Ask follow-up
response = requests.post(f"{BASE_URL}/ask", json={"session_id": session_id, "text": "What's in that document?"})
data = response.json()
print("\nFollow-up question:")
print(f"Rewrite: {data['rewrite']}")
print(f"Answer: {data['answer'][:200]}...")
print(f"Citations: {data['citations']}")

# Check memory by asking another
response = requests.post(f"{BASE_URL}/ask", json={"session_id": session_id, "text": "Tell me more about the approval."})
data = response.json()
print("\nThird question:")
print(f"Rewrite: {data['rewrite']}")
print(f"Answer: {data['answer'][:200]}...")
