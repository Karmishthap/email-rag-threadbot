import sys
sys.path.append('.')

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict
import uuid
import json
import time
from pathlib import Path
from datetime import datetime

from src.retriever import BM25Retriever
from src.memory import ConversationMemory, QueryRewriter
from src.generator import AnswerGenerator

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Email RAG Chatbot API")

# Enable CORS for local testing with UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
retriever = None
sessions = {}  # session_id -> {thread_id, memory, rewriter}
runs_dir = Path("runs")
runs_dir.mkdir(exist_ok=True)

# Models
class StartSessionRequest(BaseModel):
    thread_id: str

class StartSessionResponse(BaseModel):
    session_id: str
    thread_id: str
    message: str

class AskRequest(BaseModel):
    session_id: str
    text: str

class AskResponse(BaseModel):
    answer: str
    citations: List[Dict]
    rewrite: str
    retrieved: List[Dict]
    trace_id: str
    latency_seconds: float
    token_usage: Dict

class SwitchThreadRequest(BaseModel):
    session_id: str
    thread_id: str

class ResetSessionRequest(BaseModel):
    session_id: str

@app.on_event("startup")
async def startup_event():
    """Initialize retriever on startup."""
    global retriever
    print("Loading retriever...")
    retriever = BM25Retriever()
    print(f"Retriever loaded with {len(retriever.corpus)} documents")

@app.get("/")
async def root():
    return {"message": "Email RAG Chatbot API", "status": "running"}

@app.get("/threads")
async def get_threads():
    """Get all available threads."""
    threads = retriever.get_threads()
    return {"threads": threads, "count": len(threads)}

@app.post("/start_session", response_model=StartSessionResponse)
async def start_session(req: StartSessionRequest):
    """Start a new session locked to a thread."""
    timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    session_id = timestamp_str

    # Verify thread exists
    threads = retriever.get_threads()
    thread_ids = [t['thread_id'] for t in threads]

    if req.thread_id not in thread_ids:
        raise HTTPException(status_code=404, detail=f"Thread {req.thread_id} not found")

    # Create session
    memory = ConversationMemory(thread_id=req.thread_id)
    rewriter = QueryRewriter(memory)

    sessions[session_id] = {
        'thread_id': req.thread_id,
        'memory': memory,
        'rewriter': rewriter,
        'generator': AnswerGenerator(),
        'created_at': datetime.now().isoformat()
    }

    # Create session log directory
    session_dir = runs_dir / session_id
    session_dir.mkdir(exist_ok=True)

    return StartSessionResponse(
        session_id=session_id,
        thread_id=req.thread_id,
        message=f"Session started for thread {req.thread_id}"
    )

@app.post("/ask", response_model=AskResponse)
async def ask(req: AskRequest, search_outside_thread: bool = False):
    """Ask a question in the current session."""
    if req.session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[req.session_id]
    memory = session['memory']
    rewriter = session['rewriter']
    generator = session['generator']
    thread_id = session['thread_id']
    
    start_time = time.time()
    trace_id = str(uuid.uuid4())
    
    # Rewrite query
    rewritten_query = rewriter.rewrite(req.text)
    
    # Retrieve documents
    retrieved = retriever.retrieve(
        query=rewritten_query,
        thread_id=thread_id,
        top_k=8
    )
    
    # Extract entities from retrieved docs
    memory.extract_entities(req.text, retrieved)
    
    # Generate answer
    answer, citations, token_usage = generator.generate(
        query=req.text,
        retrieved_docs=retrieved,
        top_k=3
    )
    
    # Update memory
    memory.add_turn(req.text, answer, citations=citations)
    
    # Calculate latency
    latency = time.time() - start_time
    
    # Log trace
    trace = {
        'trace_id': trace_id,
        'session_id': req.session_id,
        'thread_id': thread_id,
        'timestamp': datetime.now().isoformat(),
        'user_text': req.text,
        'rewritten_query': rewritten_query,
        'retrieved': [
            {
                'idx': r['idx'],
                'type': r['type'],
                'score': r['score'],
                'message_id': r.get('message_id'),
                'filename': r.get('filename'),
                'page_no': r.get('page_no')
            }
            for r in retrieved
        ],
        'citations_used': citations,
        'answer': answer,
        'latency_seconds': latency,
        'token_usage': token_usage
    }
    
    # Write to trace.jsonl
    trace_file = runs_dir / req.session_id / 'trace.jsonl'
    with open(trace_file, 'a') as f:
        f.write(json.dumps(trace) + '\n')
    
    # Prepare response
    retrieved_summary = [
        {
            'idx': r['idx'],
            'type': r['type'],
            'score': round(r['score'], 3),
            'preview': r['text'][:100] + '...'
        }
        for r in retrieved[:5]
    ]
    
    return AskResponse(
        answer=answer,
        citations=citations,
        rewrite=rewritten_query,
        retrieved=retrieved_summary,
        trace_id=trace_id,
        latency_seconds=latency
    )

@app.post("/switch_thread")
async def switch_thread(req: SwitchThreadRequest):
    """Switch to a different thread in existing session."""
    if req.session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Verify thread exists
    threads = retriever.get_threads()
    thread_ids = [t['thread_id'] for t in threads]
    
    if req.thread_id not in thread_ids:
        raise HTTPException(status_code=404, detail=f"Thread {req.thread_id} not found")
    
    # Update session
    session = sessions[req.session_id]
    session['thread_id'] = req.thread_id
    session['memory'] = ConversationMemory(thread_id=req.thread_id)
    session['rewriter'] = QueryRewriter(session['memory'])
    
    return {"message": f"Switched to thread {req.thread_id}"}

@app.post("/reset_session")
async def reset_session(req: ResetSessionRequest):
    """Reset session memory."""
    if req.session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = sessions[req.session_id]
    thread_id = session['thread_id']
    
    # Reset memory
    session['memory'] = ConversationMemory(thread_id=thread_id)
    session['rewriter'] = QueryRewriter(session['memory'])
    
    return {"message": "Session memory reset"}

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
