"""Unit tests for BM25Retriever."""
from src.retriever import BM25Retriever

def test_retriever():
    print("=" * 50)
    print("Testing BM25Retriever")
    print("=" * 50)

    # Test baseline BM25
    print("\n1. Testing baseline BM25 retrieval...")
    retriever_bm25 = BM25Retriever(enable_vector=False, enable_reranker=False)
    results_bm25 = retriever_bm25.retrieve("storage vendor approval", top_k=5)
    print(f"✓ BM25 retrieved {len(results_bm25)} results")
    if results_bm25:
        print(f"  Top result score: {results_bm25[0]['score']:.4f}")
        print(f"  Top result type: {results_bm25[0]['type']}")

    # Test with vector search
    print("\n2. Testing BM25 + vector search...")
    retriever_vector = BM25Retriever(enable_vector=True, enable_reranker=False)
    results_vector = retriever_vector.retrieve("storage vendor approval", top_k=5)
    print(f"✓ Vector retrieved {len(results_vector)} results")
    if results_vector:
        print(f"  Top result score: {results_vector[0]['score']:.4f}")
        print(f"  Top result type: {results_vector[0]['type']}")
        if 'vector_score' in results_vector[0]:
            print(f"  Vector score: {results_vector[0]['vector_score']:.4f}")

    # Test with reranker
    print("\n3. Testing BM25 + vector + reranker...")
    retriever_reranker = BM25Retriever(enable_vector=True, enable_reranker=True)
    results_reranker = retriever_reranker.retrieve("storage vendor approval", top_k=5)
    print(f"✓ Reranker retrieved {len(results_reranker)} results")
    if results_reranker:
        print(f"  Top result score: {results_reranker[0]['score']:.4f}")
        print(f"  Top result type: {results_reranker[0]['type']}")
        if 'rerank_score' in results_reranker[0]:
            print(f"  Rerank score: {results_reranker[0]['rerank_score']:.4f}")

    # Test thread filtering
    threads = retriever_bm25.get_threads()
    if threads:
        print(f"\n4. Testing thread filtering...")
        thread_id = threads[0]['thread_id']
        results_thread = retriever_bm25.retrieve("storage vendor approval", thread_id=thread_id, top_k=5)
        print(f"✓ Thread {thread_id} retrieved {len(results_thread)} results")

    print("\n✓ Retriever tests complete!")

if __name__ == '__main__':
    test_retriever()
