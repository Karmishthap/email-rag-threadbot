"""Quick test script to verify the system works."""
import requests
import json

BASE_URL = "http://localhost:8001"

def test_system():
    print("=" * 50)
    print("Testing Email RAG Chatbot System")
    print("=" * 50)
    
    # Get available threads
    print("\n1. Getting available threads...")
    resp = requests.get(f"{BASE_URL}/threads")
    threads = resp.json()['threads']
    print(f"Found {len(threads)} threads")
    
    if not threads:
        print("❌ No threads found. Run ingest.py first!")
        return
    
    # Start session with first thread
    thread_id = threads[0]['thread_id']
    print(f"\n2. Starting session with thread: {thread_id}")
    resp = requests.post(f"{BASE_URL}/start_session", json={"thread_id": thread_id})
    session_data = resp.json()
    session_id = session_data['session_id']
    print(f"✓ Session created: {session_id}")
    
    # Ask questions
    questions = [
        "What is this thread about?",
        "Who sent that email?",
        "Are there any attachments?"
    ]
    
    for i, q in enumerate(questions, 1):
        print(f"\n3.{i} Asking: '{q}'")
        resp = requests.post(
            f"{BASE_URL}/ask",
            json={"session_id": session_id, "text": q}
        )
        result = resp.json()
        
        print(f"  Rewrite: {result['rewrite']}")
        print(f"  Retrieved: {len(result['retrieved'])} docs")
        print(f"  Answer: {result['answer'][:150]}...")
        print(f"  Citations: {result['citations']}")
    
    print("\n" + "=" * 50)
    print("✓ Test complete!")
    print(f"Check runs/{session_id}/trace.jsonl for logs")
    print("=" * 50)

if __name__ == '__main__':
    test_system()