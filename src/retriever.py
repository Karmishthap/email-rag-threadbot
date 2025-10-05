import json
from pathlib import Path
from typing import List, Dict
from rank_bm25 import BM25Okapi
import re
import faiss
import numpy as np

class BM25Retriever:
    def __init__(self, data_dir: str = "data/processed", enable_vector: bool = False, enable_reranker: bool = False):
        self.data_dir = Path(data_dir)
        self.emails = []
        self.attachments = []
        self.corpus = []
        self.metadata = []
        self.bm25 = None
        self.enable_vector = enable_vector
        self.enable_reranker = enable_reranker
        self.model = None
        self.vector_index = None
        self.reranker_model = None

        self._load_data()
        self._build_index()
    
    def _load_data(self):
        """Load parsed emails and attachments."""
        with open(self.data_dir / 'emails.json', 'r') as f:
            self.emails = json.load(f)
        
        with open(self.data_dir / 'attachments.json', 'r') as f:
            self.attachments = json.load(f)
    
    def _tokenize(self, text: str) -> List[str]:
        """Simple tokenization."""
        text = text.lower()
        tokens = re.findall(r'\b\w+\b', text)
        return tokens
    
    def _build_index(self):
        """Build BM25 index from emails and attachments."""
        # Index emails (one chunk per message)
        for email in self.emails:
            text = f"{email['subject']} {email['body']}"
            self.corpus.append(self._tokenize(text))
            self.metadata.append({
                'type': 'email',
                'message_id': email['message_id'],
                'thread_id': email['thread_id'],
                'doc_id': email['message_id'],
                'text': text,
                'date': email['date'],
                'from': email['from']
            })
        
        # Index attachments (chunked)
        for att in self.attachments:
            self.corpus.append(self._tokenize(att['text']))
            meta = {
                'type': 'attachment',
                'doc_id': att['doc_id'],
                'filename': att['filename'],
                'text': att['text'],
                'att_type': att['type']
            }
            if 'page_no' in att:
                meta['page_no'] = att['page_no']
            if 'chunk_no' in att:
                meta['chunk_no'] = att['chunk_no']
            
            self.metadata.append(meta)
        
        # Build BM25 index
        self.bm25 = BM25Okapi(self.corpus)
        print(f"Indexed {len(self.corpus)} documents")

        # Build vector index if enabled
        if self.enable_vector:
            self._build_vector_index()

        # Load reranker model if enabled
        if self.enable_reranker:
            self._load_reranker()

    def _load_reranker(self):
        """Load cross-encoder reranker model."""
        from sentence_transformers import CrossEncoder
        print("Loading reranker model...")
        self.reranker_model = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')

    def _build_vector_index(self):
        """Build FAISS vector index for semantic search."""
        from sentence_transformers import SentenceTransformer
        print("Loading sentence transformer model...")
        self.model = SentenceTransformer('all-MiniLM-L6-v2')  # Small, fast model

        print("Encoding documents...")
        # Join tokens back to string for encoding
        docs_as_text = [' '.join(doc) for doc in self.corpus]
        embeddings = self.model.encode(docs_as_text, show_progress_bar=True)

        # Normalize for cosine similarity
        embeddings = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)

        # Build FAISS index
        self.vector_index = faiss.IndexFlatIP(embeddings.shape[1])  # Inner product for cosine
        self.vector_index.add(embeddings.astype('float32'))
        print(f"Vector index built with {len(embeddings)} vectors")

    def retrieve(self, query: str, thread_id: str = None, top_k: int = 8) -> List[Dict]:
        """Retrieve top-k documents for query using BM25 or combined BM25 + vector search."""
        query_tokens = self._tokenize(query)
        bm25_scores = self.bm25.get_scores(query_tokens)

        if self.enable_vector and self.vector_index is not None:
            # Get vector scores for all documents
            query_embedding = self.model.encode([query])[0]
            query_embedding = query_embedding / np.linalg.norm(query_embedding)
            vector_scores, _ = self.vector_index.search(
                query_embedding.reshape(1, -1).astype('float32'),
                self.vector_index.ntotal
            )
            vector_scores = vector_scores[0]  # shape (n_total,)

            # Combine scores: BM25 + weighted vector similarity
            combined_scores = []
            for idx in range(len(bm25_scores)):
                bm25_score = bm25_scores[idx]
                vector_score = vector_scores[idx]
                combined = bm25_score + vector_score * 10  # Weight vector similarity higher
                combined_scores.append((idx, combined, bm25_score, vector_score))

            # Sort by combined score
            combined_scores.sort(key=lambda x: x[1], reverse=True)

            # Build results list
            results = []
            for idx, combined_score, bm25_score, vector_score in combined_scores:
                if combined_score > 0:
                    meta = self.metadata[idx].copy()
                    meta['score'] = float(combined_score)
                    meta['bm25_score'] = float(bm25_score)
                    meta['vector_score'] = float(vector_score)
                    meta['idx'] = idx
                    results.append(meta)
        else:
            # BM25 only
            results = []
            for idx, score in enumerate(bm25_scores):
                if score > 0:
                    meta = self.metadata[idx].copy()
                    meta['score'] = float(score)
                    meta['idx'] = idx
                    results.append(meta)

            # Sort by score
            results.sort(key=lambda x: x['score'], reverse=True)

        # Filter by thread if specified
        if thread_id:
            filtered = []
            for r in results:
                if r['type'] == 'email' and r.get('thread_id') == thread_id:
                    filtered.append(r)
                elif r['type'] == 'attachment':
                    # Keep attachments (we'll link them to messages later)
                    filtered.append(r)
            results = filtered

        return results[:top_k]
    
    def get_threads(self) -> List[Dict]:
        """Get all available threads."""
        threads = {}
        for email in self.emails:
            tid = email['thread_id']
            if tid not in threads:
                threads[tid] = {
                    'thread_id': tid,
                    'subject': email['subject'],
                    'message_count': 0
                }
            threads[tid]['message_count'] += 1
        return list(threads.values())

if __name__ == '__main__':
    retriever = BM25Retriever()
    threads = retriever.get_threads()
    print(f"Found {len(threads)} threads")
    
    # Test retrieval
    if threads:
        results = retriever.retrieve("storage vendor approval", thread_id=threads[0]['thread_id'])
        print(f"\nTop result: {results[0] if results else 'None'}")