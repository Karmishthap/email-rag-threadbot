import requests

BASE_URL = "http://localhost:8001"

# Use the same session_id from previous test
session_id = "21838e51-d2db-4621-9730-9a3925d33b6e"  # From previous run

# Test thread switching
print("Testing thread switching...")
response = requests.post(f"{BASE_URL}/switch_thread", json={"session_id": session_id, "thread_id": "unknown"})
print(f"Switch status: {response.status_code}")
if response.status_code == 200:
    print("Switched to thread 'unknown'")
else:
    print(f"Response: {response.text}")

# Ask in new thread
response = requests.post(f"{BASE_URL}/ask", json={"session_id": session_id, "text": "What is this thread about?"})
print(f"Ask in new thread status: {response.status_code}")
if response.status_code == 200:
    data = response.json()
    print(f"New thread answer: {data['answer'][:100]}...")
else:
    print(f"Response: {response.text}")

# Test reset
print("\nTesting session reset...")
response = requests.post(f"{BASE_URL}/reset_session", json={"session_id": session_id})
print(f"Reset status: {response.status_code}")
if response.status_code == 200:
    print("Session reset")
else:
    print(f"Response: {response.text}")

# Ask after reset
response = requests.post(f"{BASE_URL}/ask", json={"session_id": session_id, "text": "What was the previous question?"})
print(f"Ask after reset status: {response.status_code}")
if response.status_code == 200:
    data = response.json()
    print(f"After reset answer: {data['answer'][:100]}...")
else:
    print(f"Response: {response.text}")
