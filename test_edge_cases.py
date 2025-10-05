import requests

BASE_URL = "http://localhost:8001"

# Test invalid session ID
print("Testing invalid session ID...")
response = requests.post(f"{BASE_URL}/ask", json={"session_id": "invalid", "text": "Hello"})
print(f"Status: {response.status_code}")
print(f"Response: {response.json()}")

# Test invalid thread ID for start_session
print("\nTesting invalid thread ID...")
response = requests.post(f"{BASE_URL}/start_session", json={"thread_id": "invalid"})
print(f"Status: {response.status_code}")
print(f"Response: {response.json()}")

# Test switch_thread with invalid session
print("\nTesting switch_thread with invalid session...")
response = requests.post(f"{BASE_URL}/switch_thread", json={"session_id": "invalid", "thread_id": "b36fb47e"})
print(f"Status: {response.status_code}")
print(f"Response: {response.json()}")

# Test reset_session with invalid session
print("\nTesting reset_session with invalid session...")
response = requests.post(f"{BASE_URL}/reset_session", json={"session_id": "invalid"})
print(f"Status: {response.status_code}")
print(f"Response: {response.json()}")

# Test no relevant documents
print("\nTesting query with no relevant documents...")
response = requests.post(f"{BASE_URL}/start_session", json={"thread_id": "b36fb47e"})
session_data = response.json()
session_id = session_data["session_id"]
response = requests.post(f"{BASE_URL}/ask", json={"session_id": session_id, "text": "What is the meaning of life?"})
print(f"Status: {response.status_code}")
data = response.json()
print("Rewrite:", data['rewrite'])
print("Answer:", data['answer'][:200] + "...")

# Test global search
print("\nTesting global search...")
response = requests.post(f"{BASE_URL}/ask?search_outside_thread=true", json={"session_id": session_id, "text": "What is the request from Steve Kean?"})
print(f"Status: {response.status_code}")
data = response.json()
print("Rewrite:", data['rewrite'])
print("Answer length:", len(data['answer']))
