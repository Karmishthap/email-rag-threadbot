import re
from typing import List, Dict, Optional
from datetime import datetime

class ConversationMemory:
    """Simple conversation memory with entity tracking."""
    
    def __init__(self, thread_id: str):
        self.thread_id = thread_id
        self.turns = []  # List of (user_text, bot_answer) tuples
        self.entities = {
            'people': set(),
            'dates': set(),
            'amounts': set(),
            'filenames': set()
        }
    
    def add_turn(self, user_text: str, bot_answer: str, citations: Optional[List] = None):
        """Add a conversation turn."""
        self.turns.append((user_text, bot_answer, citations))
        # Keep only last 5 turns
        if len(self.turns) > 5:
            self.turns = self.turns[-5:]
    
    def extract_entities(self, text: str, retrieved_docs: List[Dict]):
        """Extract and store entities from text and retrieved docs."""
        # Extract filenames
        filename_pattern = r'\b[\w\-]+\.(pdf|docx?|txt|html)\b'
        filenames = re.findall(filename_pattern, text, re.IGNORECASE)
        self.entities['filenames'].update([f[0] for f in filenames])
        
        # Extract from retrieved docs
        for doc in retrieved_docs:
            if doc['type'] == 'attachment':
                self.entities['filenames'].add(doc.get('filename', ''))
            
            if doc['type'] == 'email':
                # Extract email addresses as people
                email_pattern = r'\b[\w\.-]+@[\w\.-]+\.\w+\b'
                emails = re.findall(email_pattern, doc.get('from', ''))
                self.entities['people'].update(emails)
        
        # Extract dates
        date_patterns = [
            r'\d{1,2}/\d{1,2}/\d{2,4}',
            r'\d{4}-\d{2}-\d{2}',
            r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},?\s+\d{4}'
        ]
        for pattern in date_patterns:
            dates = re.findall(pattern, text, re.IGNORECASE)
            self.entities['dates'].update(dates)
        
        # Extract amounts
        amount_pattern = r'\$[\d,]+\.?\d*'
        amounts = re.findall(amount_pattern, text)
        self.entities['amounts'].update(amounts)
    
    def get_recent_context(self, n: int = 3) -> str:
        """Get recent conversation context."""
        if not self.turns:
            return ""
        
        recent = self.turns[-n:]
        context = []
        for turn in recent:
            user, bot, _ = turn
            context.append(f"User: {user}")
            context.append(f"Bot: {bot}")
        return "\n".join(context)


class QueryRewriter:
    """Rewrite queries using conversation memory."""
    
    def __init__(self, memory: ConversationMemory):
        self.memory = memory
    
    def rewrite(self, query: str) -> str:
        """Rewrite query by resolving pronouns and references."""
        rewritten = query
        
        # Resolve "that", "it", "this" with recent entities
        if re.search(r'\b(that|it|this)\b', query, re.IGNORECASE):
            # Try to resolve with recent filenames
            if self.memory.entities['filenames']:
                recent_file = list(self.memory.entities['filenames'])[-1]
                rewritten = re.sub(
                    r'\b(that|it|this)\b',
                    recent_file,
                    rewritten,
                    count=1,
                    flags=re.IGNORECASE
                )
        
        # Resolve "the approval", "the document" with context
        if re.search(r'\bthe (approval|document|file|email|report)\b', query, re.IGNORECASE):
            context = self.memory.get_recent_context(n=1)
            if context:
                # Extract key terms from recent context
                key_terms = self._extract_key_terms(context)
                if key_terms:
                    rewritten = f"{query} (related to: {', '.join(key_terms[:3])})"
        
        # Add temporal context if query asks "when"
        if re.search(r'\bwhen\b', query, re.IGNORECASE) and self.memory.entities['dates']:
            recent_date = list(self.memory.entities['dates'])[-1]
            rewritten = f"{query} [recent context mentions: {recent_date}]"
        
        return rewritten if rewritten != query else query
    
    def _extract_key_terms(self, text: str) -> List[str]:
        """Extract key terms from text (simple version)."""
        # Remove common words
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for'}
        words = re.findall(r'\b\w+\b', text.lower())
        key_terms = [w for w in words if len(w) > 3 and w not in stop_words]
        
        # Get unique terms
        seen = set()
        unique = []
        for term in key_terms:
            if term not in seen:
                seen.add(term)
                unique.append(term)
        
        return unique[:5]


if __name__ == '__main__':
    # Test
    memory = ConversationMemory(thread_id="T-001")
    memory.entities['filenames'].add("contract_v2.pdf")
    
    rewriter = QueryRewriter(memory)
    
    query1 = "What's in that document?"
    rewritten1 = rewriter.rewrite(query1)
    print(f"Original: {query1}")
    print(f"Rewritten: {rewritten1}")