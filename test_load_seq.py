import requests
import time

BASE_URL = "http://localhost:8001"

# Start a session
response = requests.post(f"{BASE_URL}/start_session", json={"thread_id": "b36fb47e"})
session_data = response.json()
session_id = session_data["session_id"]

def ask_question(question):
    start = time.time()
    response = requests.post(f"{BASE_URL}/ask", json={"session_id": session_id, "text": question})
    latency = time.time() - start
    if response.status_code == 200:
        data = response.json()
        return response.status_code, latency, len(data.get('answer', ''))
    else:
        return response.status_code, latency, 0

# Test sequential requests
questions = [
    "What is the request from Steve Kean?",
    "Who sent the email?",
    "What attachments are mentioned?",
    "When was this sent?",
    "What is the subject?"
] * 5  # 25 requests

print("Testing sequential load with 25 requests...")
start_time = time.time()

results = []
for q in questions:
    result = ask_question(q)
    results.append(result)

total_time = time.time() - start_time
statuses = [r[0] for r in results]
latencies = [r[1] for r in results]
answer_lengths = [r[2] for r in results]

print(f"Total time: {total_time:.2f}s")
print(f"Requests per second: {len(results)/total_time:.2f}")
print(f"Status codes: {set(statuses)}")
print(f"Average latency: {sum(latencies)/len(latencies):.2f}s")
print(f"Max latency: {max(latencies):.2f}s")
print(f"Min latency: {min(latencies):.2f}s")
print(f"Average answer length: {sum(answer_lengths)/len(answer_lengths):.0f} chars")
