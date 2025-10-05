from typing import List, Dict, Tuple
import re

import os
from groq import Groq
from typing import List, Dict, Tuple
import re

class AnswerGenerator:
    """Generate grounded answers with inline citations using LLM."""
    
    def __init__(self):
        self.client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    
    def generate(self, query: str, retrieved_docs: List[Dict], top_k: int = 5) -> Tuple[str, List[Dict], Dict]:
        """
        Generate answer from retrieved docs with citations using LLM.
        Returns (answer_text, citations_used, token_usage)
        """
        if not retrieved_docs:
            return "I couldn't find any relevant information in this thread to answer your question.", [], {}
        
        # Filter only relevant docs (score > threshold)
        relevant_docs = [d for d in retrieved_docs if d.get('score', 0) > 0.5]
        if not relevant_docs:
            return "I found some documents but they don't seem relevant to your question. Could you rephrase?", [], {}
        
        # Take top-k most relevant
        top_docs = relevant_docs[:top_k]
        
        # Prepare context from top docs
        context = ""
        for i, doc in enumerate(top_docs):
            text_snippet = doc['text'][:500].strip()
            if doc['type'] == 'email':
                context += f"Email {i+1} (ID: {doc['message_id']}): {text_snippet}\n\n"
            elif doc['type'] == 'attachment':
                msg_id = doc.get('message_id', 'unknown')
                context += f"Attachment {i+1} (File: {doc['filename']}, Message: {msg_id}): {text_snippet}\n\n"
        
        # Create prompt
        prompt = f'''You are an AI assistant answering questions based on email threads and attachments.

Question: {query}

Relevant documents:
{context}

Instructions:
- Answer the question using only the information from the provided documents.
- Include inline citations using [msg: message_id] for emails or [file: filename] for attachments.
- If the documents don't contain enough information, say so.
- Keep the answer concise but comprehensive.
- Use the exact message IDs or filenames for citations.

Answer:'''
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=500,
                temperature=0.1
            )
            
            answer = response.choices[0].message.content.strip()
            token_usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens
            }
            
            # Extract citations used (simple regex for message IDs and filenames)
            citations_used = []
            message_ids = re.findall(r'\\[msg:\\s*([^\\]]+)\\]', answer)
            filenames = re.findall(r'\\[file:\\s*([^\\]]+)\\]', answer)
            
            for mid in set(message_ids):
                citations_used.append({"message_id": mid})
            for fname in set(filenames):
                citations_used.append({"filename": fname})
            
            return answer, citations_used, token_usage
        
        except Exception as e:
            print(f"LLM error: {e}")
            # Fallback to rule-based
            return self._rule_based_generate(query, retrieved_docs, top_k)
    
    def _rule_based_generate(self, query: str, retrieved_docs: List[Dict], top_k: int = 5) -> Tuple[str, List[Dict], Dict]:
        """Fallback rule-based generation."""
        if not retrieved_docs:
            return "I couldn't find any relevant information in this thread to answer your question.", [], {}
        
        relevant_docs = [d for d in retrieved_docs if d.get('score', 0) > 0.5]
        if not relevant_docs:
            return "I found some documents but they don't seem relevant to your question. Could you rephrase?", [], {}
        
        top_docs = relevant_docs[:top_k]
        
        answer_parts = []
        citations_used = []
        
        for i, doc in enumerate(top_docs[:3]):
            text_snippet = doc['text'][:300].strip()
            
            if doc['type'] == 'email':
                citation = {'message_id': doc['message_id']}
                sentences = re.split(r'[.!?]\\s+', text_snippet)
                if sentences:
                    key_sentence = sentences[0].strip()
                    answer_parts.append(f"{key_sentence} [msg: {doc['message_id']}]")
                citations_used.append(citation)
            
            elif doc['type'] == 'attachment':
                msg_id = doc.get('message_id', 'unknown')
                citation = {'message_id': msg_id, 'filename': doc['filename']}
                sentences = re.split(r'[.!?]\\s+', text_snippet)
                if sentences:
                    key_sentence = sentences[0].strip()
                    answer_parts.append(f"{key_sentence} [file: {doc['filename']}]")
                citations_used.append(citation)
        
        if answer_parts:
            answer = "\\n\\n".join(answer_parts)
        else:
            answer = "I found relevant documents but couldn't extract a clear answer. Here are the top results for your review."
        
        return answer, citations_used, {}
    
    def _summarize_text(self, text: str) -> str:
        """Create a brief summary of text."""
        sentences = re.split(r'[.!?]\\s+', text)
        if sentences:
            first = sentences[0].strip()
            if first and not first[0].isupper():
                first = first[0].lower() + first[1:]
            return first + "."
        return text[:150] + "..."
    
    def format_timeline(self, retrieved_docs: List[Dict]) -> str:
        """Format a timeline of who said what and when."""
        email_docs = [d for d in retrieved_docs if d['type'] == 'email']
        
        if not email_docs:
            return "No email messages found for timeline."
        
        timeline_parts = []
        for doc in email_docs[:5]:
            date = doc.get('date', 'Unknown date')
            sender = doc.get('from', 'Unknown sender')
            text_preview = doc['text'][:100].strip()
            
            timeline_parts.append(
                f"**{date}** - {sender} [msg: {doc['message_id']}]:\\n{text_preview}..."
            )
        
        return "\\n\\n".join(timeline_parts)
    
    def ask_clarification(self, query: str, retrieved_docs: List[Dict]) -> str:
        """Generate a clarification question if results are ambiguous."""
        if not retrieved_docs:
            return "Could you provide more context? I couldn't find anything matching your question in this thread."
        
        email_count = sum(1 for d in retrieved_docs if d['type'] == 'email')
        att_count = sum(1 for d in retrieved_docs if d['type'] == 'attachment')
        
        if email_count > 0 and att_count > 0:
            return "I found both emails and attachments that might be relevant. Are you asking about the email thread itself, or content from the attachments?"
        
        return "Could you be more specific about what you're looking for?"
    
    def _summarize_text(self, text: str) -> str:
        """Create a brief summary of text."""
        # Simple extraction of first sentence or key phrase
        sentences = re.split(r'[.!?]\s+', text)
        if sentences:
            first = sentences[0].strip()
            # Lowercase first word if it's not a proper noun
            if first and not first[0].isupper():
                first = first[0].lower() + first[1:]
            return first + "."
        return text[:150] + "..."
    
    def format_timeline(self, retrieved_docs: List[Dict]) -> str:
        """Format a timeline of who said what and when."""
        email_docs = [d for d in retrieved_docs if d['type'] == 'email']
        
        if not email_docs:
            return "No email messages found for timeline."
        
        # Sort by date (simplified - assumes date field exists)
        timeline_parts = []
        for doc in email_docs[:5]:  # Top 5
            date = doc.get('date', 'Unknown date')
            sender = doc.get('from', 'Unknown sender')
            text_preview = doc['text'][:100].strip()
            
            timeline_parts.append(
                f"**{date}** - {sender} [msg: {doc['message_id']}]:\n{text_preview}..."
            )
        
        return "\n\n".join(timeline_parts)
    
    def ask_clarification(self, query: str, retrieved_docs: List[Dict]) -> str:
        """Generate a clarification question if results are ambiguous."""
        if not retrieved_docs:
            return "Could you provide more context? I couldn't find anything matching your question in this thread."
        
        # Check if we have multiple different sources
        email_count = sum(1 for d in retrieved_docs if d['type'] == 'email')
        att_count = sum(1 for d in retrieved_docs if d['type'] == 'attachment')
        
        if email_count > 0 and att_count > 0:
            return "I found both emails and attachments that might be relevant. Are you asking about the email thread itself, or content from the attachments?"
        
        return "Could you be more specific about what you're looking for?"


if __name__ == '__main__':
    # Test
    generator = AnswerGenerator()
    
    test_docs = [
        {
            'type': 'email',
            'message_id': 'msg_001',
            'thread_id': 'T-001',
            'text': 'We approved the storage vendor contract for $50,000.',
            'score': 2.5
        },
        {
            'type': 'attachment',
            'doc_id': 'att_001',
            'filename': 'contract.pdf',
            'page_no': 2,
            'text': 'Total contract value: $50,000. Payment terms: Net 30.',
            'score': 2.1
        }
    ]
    
    answer, citations = generator.generate("What was approved?", test_docs)
    print("Answer:", answer)
    print("\nCitations:", citations)