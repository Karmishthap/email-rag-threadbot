import os
import json
import email
import hashlib
import csv
from pathlib import Path
from email import policy
from email.parser import BytesParser
from datetime import datetime
from typing import Dict, List, Optional
import fitz  # PyMuPDF
from docx import Document
from bs4 import BeautifulSoup
import re

class EmailParser:
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.raw_dir = self.data_dir / "raw"
        self.processed_dir = self.data_dir / "processed"
        self.processed_dir.mkdir(parents=True, exist_ok=True)
        
    def parse_eml(self, filepath: Path) -> Optional[Dict]:
        """Parse .eml file and extract metadata + body."""
        try:
            with open(filepath, 'rb') as f:
                msg = BytesParser(policy=policy.default).parse(f)
            
            # Generate message_id
            msg_id = msg.get('Message-ID', '').strip('<>') or self._gen_id(filepath)
            
            # Extract thread_id from subject or References
            subject = msg.get('Subject', '')
            thread_id = self._extract_thread_id(msg)
            
            # Get plain text body
            body = self._extract_body(msg)
            
            return {
                'message_id': msg_id,
                'thread_id': thread_id,
                'date': str(msg.get('Date', '')),
                'from': msg.get('From', ''),
                'to': msg.get('To', ''),
                'cc': msg.get('Cc', ''),
                'subject': subject,
                'body': body,
                'filepath': str(filepath)
            }
        except Exception as e:
            print(f"Error parsing {filepath}: {e}")
            return None
    
    def _gen_id(self, filepath: Path) -> str:
        """Generate ID from filepath."""
        return hashlib.md5(str(filepath).encode()).hexdigest()[:12]
    
    def _extract_thread_id(self, msg) -> str:
        """Extract thread ID from References, In-Reply-To, or Message-ID."""
        references = msg.get('References', '')
        if references:
            refs = references.split()
            if refs:
                return refs[0].strip('<>')
        in_reply_to = msg.get('In-Reply-To', '').strip('<>')
        if in_reply_to:
            return in_reply_to
        msg_id = msg.get('Message-ID', '').strip('<>')
        if msg_id:
            return msg_id
        # Fallback to subject hash
        subject = msg.get('Subject', '')
        clean_subject = re.sub(r'^(Re|Fwd|Fw):\s*', '', subject, flags=re.IGNORECASE).strip()
        return hashlib.md5(clean_subject.encode()).hexdigest()[:8]
    
    def _extract_body(self, msg) -> str:
        """Extract plain text body."""
        body = ""
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == 'text/plain':
                    payload = part.get_payload(decode=True)
                    if isinstance(payload, bytes):
                        body += payload.decode('utf-8', errors='ignore')
                    else:
                        body += str(payload)
        else:
            if msg.get_content_type() == 'text/plain':
                payload = msg.get_payload(decode=True)
                if isinstance(payload, bytes):
                    body = payload.decode('utf-8', errors='ignore')
                else:
                    body = str(payload)
        return body.strip()

    def parse_csv_emails(self, csv_path: Path, max_messages: int = 300) -> List[Dict]:
        """Parse emails from CSV file."""
        emails = []
        try:
            with open(csv_path, 'r', encoding='utf-8', errors='ignore') as f:
                reader = csv.DictReader(f)
                for i, row in enumerate(reader):
                    if i >= max_messages:
                        break
                    message_str = row.get('message', '')
                    if message_str:
                        # Parse the message string as email
                        msg = email.message_from_string(message_str)
                        parsed = self._parse_email_from_msg(msg, row.get('file', ''))
                        if parsed:
                            emails.append(parsed)
        except Exception as e:
            print(f"Error parsing CSV {csv_path}: {e}")
        return emails

    def _parse_email_from_msg(self, msg, filepath: str) -> Optional[Dict]:
        """Parse email from message object, similar to parse_eml."""
        try:
            # Generate message_id
            msg_id = msg.get('Message-ID', '').strip('<>') or self._gen_id_from_str(filepath)

            # Extract thread_id from References, In-Reply-To, or Message-ID
            thread_id = self._extract_thread_id(msg)

            # Get plain text body
            body = self._extract_body(msg)

            subject = msg.get('Subject', '')

            return {
                'message_id': msg_id,
                'thread_id': thread_id,
                'date': str(msg.get('Date', '')),
                'from': msg.get('From', ''),
                'to': msg.get('To', ''),
                'cc': msg.get('Cc', ''),
                'subject': subject,
                'body': body,
                'filepath': filepath
            }
        except Exception as e:
            print(f"Error parsing message from {filepath}: {e}")
            return None

    def _gen_id_from_str(self, s: str) -> str:
        """Generate ID from string."""
        return hashlib.md5(s.encode()).hexdigest()[:12]
    
    def parse_pdf(self, filepath: Path) -> List[Dict]:
        """Parse PDF and return chunks with page numbers, using OCR for scanned PDFs."""
        import pytesseract
        from PIL import Image
        import fitz  # PyMuPDF

        chunks = []
        try:
            doc = fitz.open(filepath)
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text()
                if not text.strip():
                    # Use OCR for scanned page
                    pix = page.get_pixmap()
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    text = pytesseract.image_to_string(img)
                if text.strip():
                    chunks.append({
                        'page_no': page_num + 1,
                        'text': text.strip(),
                        'filepath': str(filepath)
                    })
            doc.close()
        except Exception as e:
            print(f"Error parsing PDF {filepath}: {e}")
        return chunks
    
    def parse_docx(self, filepath: Path) -> str:
        """Parse DOCX and return text."""
        try:
            doc = Document(filepath)
            return '\n'.join([para.text for para in doc.paragraphs])
        except Exception as e:
            print(f"Error parsing DOCX {filepath}: {e}")
            return ""
    
    def parse_txt(self, filepath: Path) -> str:
        """Parse TXT file."""
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        except Exception as e:
            print(f"Error parsing TXT {filepath}: {e}")
            return ""
    
    def parse_html(self, filepath: Path) -> str:
        """Parse HTML and extract text."""
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                soup = BeautifulSoup(f.read(), 'lxml')
                return soup.get_text(separator='\n', strip=True)
        except Exception as e:
            print(f"Error parsing HTML {filepath}: {e}")
            return ""
    
    def chunk_text(self, text: str, chunk_size: int = 300, overlap: int = 50) -> List[str]:
        """Split text into overlapping chunks (token estimate: ~4 chars = 1 token)."""
        char_size = chunk_size * 4
        char_overlap = overlap * 4
        
        chunks = []
        start = 0
        while start < len(text):
            end = start + char_size
            chunk = text[start:end]
            if chunk.strip():
                chunks.append(chunk.strip())
            start += (char_size - char_overlap)
        return chunks
    
    def ingest_all(self, max_messages: int = 300):
        """Ingest all emails and attachments."""
        emails = []
        attachments = []

        # Check for CSV file
        csv_file = self.raw_dir / 'emails.csv'
        if csv_file.exists():
            print(f"Parsing emails from CSV file...")
            emails = self.parse_csv_emails(csv_file, max_messages)
        else:
            # Parse emails from .eml files
            eml_files = list(self.raw_dir.glob("**/*.eml"))[:max_messages]
            print(f"Parsing {len(eml_files)} emails...")

            for eml_file in eml_files:
                parsed = self.parse_eml(eml_file)
                if parsed:
                    emails.append(parsed)
        
        # Parse attachments
        att_patterns = ["**/*.pdf", "**/*.docx", "**/*.txt", "**/*.html"]
        for pattern in att_patterns:
            for att_file in self.raw_dir.glob(pattern):
                ext = att_file.suffix.lower()
                
                if ext == '.pdf':
                    chunks = self.parse_pdf(att_file)
                    for chunk in chunks:
                        attachments.append({
                            'doc_id': self._gen_id(att_file),
                            'filepath': str(att_file),
                            'filename': att_file.name,
                            'type': 'pdf',
                            'page_no': chunk['page_no'],
                            'text': chunk['text']
                        })
                else:
                    if ext == '.docx':
                        text = self.parse_docx(att_file)
                    elif ext == '.txt':
                        text = self.parse_txt(att_file)
                    elif ext == '.html':
                        text = self.parse_html(att_file)
                    else:
                        continue
                    
                    if text.strip():
                        # Chunk non-PDF attachments
                        text_chunks = self.chunk_text(text)
                        for i, chunk in enumerate(text_chunks):
                            attachments.append({
                                'doc_id': self._gen_id(att_file),
                                'filepath': str(att_file),
                                'filename': att_file.name,
                                'type': ext[1:],
                                'chunk_no': i + 1,
                                'text': chunk
                            })
        
        # Save processed data
        with open(self.processed_dir / 'emails.json', 'w') as f:
            json.dump(emails, f, indent=2)
        
        with open(self.processed_dir / 'attachments.json', 'w') as f:
            json.dump(attachments, f, indent=2)
        
        print(f"Ingested {len(emails)} emails and {len(attachments)} attachment chunks")
        return emails, attachments

if __name__ == '__main__':
    parser = EmailParser()
    parser.ingest_all()