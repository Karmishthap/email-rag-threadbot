# Email RAG Chatbot

Welcome to the Email RAG Chatbot project! This is a specialized chatbot designed to answer questions about email threads using Retrieval-Augmented Generation (RAG). It focuses on staying within a selected email thread, providing accurate answers with citations to specific messages or attachments. Perfect for analyzing email conversations without getting overwhelmed by unrelated data.

Whether you're a developer setting up the system or a user exploring email data, this guide will walk you through everything step by step.

## Features

- 📧 **Thread-scoped retrieval** - Stays within selected email thread
- 🧠 **Conversation memory** - Tracks entities, resolves pronouns
- 📎 **Attachment support** - PDFs (with page numbers), DOCX, TXT, HTML
- 🎯 **Grounded citations** - Every fact cited with message ID and page number
- 🔍 **BM25 retrieval** - Fast, accurate keyword search
- 📊 **Full traceability** - All queries logged in trace.jsonl

## Setup Guide

### Prerequisites
- Python 3.8 or higher
- pip package manager

### 1. Install Dependencies

Clone or download the repository, then install the required packages:

```bash
pip install -r requirements.txt
```

### 2. Prepare Data

Place your email dataset in `data/raw/` directory. Supported formats:
- `.eml` files for emails
- Attachments in subdirectories (e.g., `attachments/`)

Example structure:
```
data/raw/
  ├── email1.eml
  ├── email2.eml
  └── attachments/
      ├── doc1.pdf
      └── doc2.docx
```

### 3. Ingest Data

Run the ingestion script to process the data:

```bash
python src/ingest.py
```

This process will:
- Parse emails and extract metadata (subject, sender, date, etc.)
- Extract text from attachments (PDFs with page numbers, DOCX, TXT, HTML)
- Save processed data to `data/processed/` directory

### 4. Start API Server

Launch the API server:

```bash
python src/api.py
```

The server will start at `http://localhost:8000`. Ensure the port is available.

### 5. Test the System

Run the test suite to verify everything is working:

```bash
python test_system.py
```

This will perform basic checks on the system functionality.

## Project Structure

This section describes the key files and directories in the project to help first-time users understand the codebase:

- `README.md`: This file you're reading, with setup instructions, usage rules, and project overview.
- `requirements.txt`: A list of all Python packages required to run the project. Install them with `pip install -r requirements.txt`.
- `src/api.py`: The main script for the API server. It handles incoming requests, manages sessions, and coordinates responses.
- `src/generator.py`: Responsible for generating answers to user questions by combining retrieved information and conversation memory.
- `src/ingest.py`: Processes raw email data, extracts text from attachments, and saves structured data for retrieval.
- `src/memory.py`: Tracks conversation context, such as entities (people, dates) and recent turns, to resolve pronouns and maintain coherence.
- `src/retriever.py`: Implements search algorithms (like BM25) to find relevant emails and attachments based on queries.
- `src/runs/`: A directory where logs of each query session are stored, including traces for debugging and analysis.
- `data/raw/`: Place your original email files (.eml) and attachments here before processing.
- `data/processed/`: Contains the output from data ingestion, including parsed emails and extracted attachment text.
- `test_*.py`: Scripts to test different parts of the system, such as retrieval, answering, and edge cases. Run them to verify functionality.
- `ui.py`: A script for the user interface (not covered in this setup guide).
- `slice_data.py`: A utility to slice or subset email datasets for testing or smaller experiments.
- `Email_Dataset_Slicing.ipynb`: A Jupyter notebook for interactive exploration and slicing of email data.
- `TODO.md`: A list of tasks and notes for ongoing development.

## API Endpoints

### GET /threads
Get all available threads.

### POST /start_session
```json
{
  "thread_id": "abc123"
}
```
Returns `session_id`.

### POST /ask
```json
{
  "session_id": "...",
  "text": "What was approved?"
}
```
Returns:
```json
{
  "answer": "...",
  "citations": [...],
  "rewrite": "...",
  "retrieved": [...],
  "trace_id": "..."
}
```

### POST /switch_thread
Switch to different thread.

### POST /reset_session
Clear conversation memory.

## Rules

### Usage Guidelines
- **Session Management**: Always start a session using `/start_session` with a valid `thread_id` before submitting queries. This initializes the conversation context.
- **Query Submission**: Use the `/ask` endpoint to submit questions. Ensure the `session_id` is provided and matches an active session.
- **Thread Switching**: To switch to a different thread, use the `/switch_thread` endpoint. This will update the session's context to the new thread.
- **Memory Reset**: Use `/reset_session` to clear conversation memory if needed, such as when starting a new topic within the same thread.
- **Data Preparation**: Ensure data is properly ingested before starting the server. The system relies on processed data in `data/processed/`.

### Limitations
- **Thread-Scoped Retrieval**: The system operates within a single email thread. It does not perform cross-thread reasoning or retrieval.
- **Supported Formats**: Only specific attachment types are supported (PDFs with page numbers, DOCX, TXT, HTML). Other formats may not be processed.
- **Query Rewriting**: Query rewriting is rule-based and may not handle complex or ambiguous queries optimally.
- **Memory Constraints**: Conversation memory tracks entities from the last 5 turns; older context may not be retained.
- **Performance**: Retrieval is optimized for keyword-based search (BM25); semantic search is optional and not enabled by default.

## Design Choices

### Retrieval: BM25 + Vector Search (Optional Bonus)
- **BM25**: Pure keyword search using `rank-bm25`
- **Vector Search**: Semantic search using Sentence Transformers + FAISS
- **Late Fusion**: Combines BM25 and vector scores for improved retrieval
- Fast, transparent, works well for factual email content

### Memory: Simple Entity Tracking
- Tracks: people, dates, amounts, filenames
- Keeps last 5 conversation turns
- Resolves pronouns using recent entities

### Chunking Strategy
- **Emails**: One chunk per message (preserves context)
- **Attachments**: 300 token chunks with 50 token overlap (char-based estimation: ~4 chars = 1 token)

### Citation Format
- Email: `[msg: <message_id>]`
- Attachment: `[msg: <message_id>, page: <page_no>]`

## Known Limitations

1. **Query rewriting is rule-based** - Could improve with LLM
2. **BM25 only** - No semantic search (optional to add)
3. **Simple entity extraction** - Uses regex patterns
4. **No cross-thread reasoning** - By design (thread-scoped)

## Testing

Sample questions for evaluation:

1. "What did [person] approve?"
2. "When was that sent?" (pronoun resolution)
3. "Compare the draft in attachment X with attachment Y"
4. "Show me a timeline of this thread"

Expected: Each answer should have clear citations.

## Logs

All queries logged to:
```
runs/<session_id>/trace.jsonl
```

Each line contains:
- User query + rewrite
- Retrieved documents (IDs, scores)
- Citations used
- Final answer
- Latency

## Performance

Typical latency (laptop, warm cache):
- BM25 retrieval: < 2.5s @ top-k=8
- With query rewriting: +0.1-0.3s

## Next Steps

Optional improvements:
- Add vector search (FAISS + sentence-transformers)
- Add reranker (bge-reranker-base)
- Use small LLM for better query rewriting
- Add streaming responses