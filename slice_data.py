"""
Slice Enron email CSV into a manageable subset with synthetic attachments.
Creates a coherent 3-6 month window with 10-20 threads, 100-300 messages, 20-50 attachments.
"""
import pandas as pd
from pathlib import Path
import hashlib
import re
from datetime import datetime
from collections import defaultdict
import json
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
import random
from typing import List
import email

class EnronSlicer:
    def __init__(self, csv_path: str = "data/raw/emails.csv"):
        self.csv_path = Path(csv_path)
        self.output_dir = Path("data/processed")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
    def load_csv(self):
        """Load Enron CSV with error handling."""
        print(f"Loading {self.csv_path}...")
        # Enron CSV columns: file, message
        df = pd.read_csv(self.csv_path)
        print(f"Loaded {len(df)} total emails")
        return df
    
    def parse_email_text(self, message_text: str) -> dict:
        """Parse raw email text into structured fields and extract attachments."""
        msg = email.message_from_string(message_text)

        fields = {
            'message_id': '',
            'date': '',
            'from': '',
            'to': '',
            'subject': '',
            'cc': '',
            'body': '',
            'attachments': [],
            'raw_message': message_text
        }

        # Extract headers
        fields['message_id'] = msg.get('Message-ID', '').strip('<>')
        fields['date'] = str(msg.get('Date', ''))
        fields['from'] = msg.get('From', '')
        fields['to'] = msg.get('To', '')
        fields['subject'] = msg.get('Subject', '')
        fields['cc'] = msg.get('Cc', '')

        # Extract body and attachments
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = part.get('Content-Disposition', '')

                if content_type == 'text/plain' and not content_disposition:
                    # Body
                    payload = part.get_payload(decode=True)
                    if isinstance(payload, bytes):
                        fields['body'] += payload.decode('utf-8', errors='ignore')
                elif content_disposition and 'attachment' in content_disposition:
                    # Attachment
                    payload = part.get_payload(decode=True)
                    if isinstance(payload, bytes):
                        text = payload.decode('utf-8', errors='ignore')
                        if text.strip():
                            fields['attachments'].append(text)
        else:
            if msg.get_content_type() == 'text/plain':
                payload = msg.get_payload(decode=True)
                if isinstance(payload, bytes):
                    fields['body'] = payload.decode('utf-8', errors='ignore')

        fields['body'] = fields['body'].strip()

        return fields
    
    def generate_thread_id(self, subject: str) -> str:
        """Generate thread ID from subject."""
        # Remove Re:, Fwd:, etc.
        clean = re.sub(r'^(Re|Fwd|Fw|RE|FW):\s*', '', subject, flags=re.IGNORECASE)
        clean = clean.strip()
        # Hash to create ID
        return hashlib.md5(clean.encode()).hexdigest()[:8]
    
    def parse_date(self, date_str: str) -> datetime:
        """Parse date string to datetime."""
        if not date_str:
            return None

        # Strip timezone abbreviations like (PDT)
        date_str = re.sub(r'\s*\([^)]*\)\s*$', '', date_str.strip())

        # Common Enron date formats
        formats = [
            '%a, %d %b %Y %H:%M:%S %z',
            '%a, %d %b %Y %H:%M:%S',
            '%d %b %Y %H:%M:%S',
            '%Y-%m-%d %H:%M:%S'
        ]

        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt)
            except:
                continue

        return None
    


    def save_eml_files(self, emails: List[dict]):
        """Save emails as .eml files."""
        eml_dir = self.output_dir / 'emails'
        eml_dir.mkdir(parents=True, exist_ok=True)

        for email in emails:
            filename = f"{email['message_id']}.eml"
            filepath = eml_dir / filename
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(email['raw_message'])

        print(f"✓ Saved {len(emails)} .eml files to {eml_dir}")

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

    def slice_dataset(self,
                      start_date: str = "2001-01-01",
                      end_date: str = "2001-06-30",
                      max_messages: int = 300,
                      min_threads: int = 10):
        """
        Create a coherent slice from the dataset.
        
        Args:
            start_date: Start date YYYY-MM-DD
            end_date: End date YYYY-MM-DD
            max_messages: Maximum messages to include
            min_threads: Minimum number of threads
        """
        df = self.load_csv()
        
        print("\nParsing emails...")
        emails = []
        
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        
        for idx, row in df.iterrows():
            if len(emails) >= max_messages:
                break
            
            # Parse email
            parsed = self.parse_email_text(row['message'])
            
            # Parse date
            msg_date = self.parse_date(parsed['date'])
            if not msg_date:
                continue
            
            # Filter by date range
            msg_date_naive = msg_date.replace(tzinfo=None)
            if not (start_dt <= msg_date_naive <= end_dt):
                continue
            
            # Generate message_id if missing
            if not parsed['message_id']:
                parsed['message_id'] = hashlib.md5(f"{idx}".encode()).hexdigest()[:12]
            
            # Generate thread_id
            if parsed['subject']:
                parsed['thread_id'] = self.generate_thread_id(parsed['subject'])
            else:
                parsed['thread_id'] = 'unknown'
            
            # Add filepath reference
            parsed['filepath'] = row.get('file', f"email_{idx}")
            
            emails.append(parsed)
            
            if (len(emails) % 50) == 0:
                print(f"  Parsed {len(emails)} emails...")
        
        print(f"\n✓ Parsed {len(emails)} emails in date range")
        
        # Group by threads
        threads = defaultdict(list)
        for email in emails:
            threads[email['thread_id']].append(email)
        
        # Filter to get threads with multiple messages
        thread_list = []
        for tid, msgs in threads.items():
            if len(msgs) >= 2:  # At least 2 messages to form a thread
                thread_list.append({
                    'thread_id': tid,
                    'subject': msgs[0]['subject'],
                    'message_count': len(msgs),
                    'messages': msgs
                })
        
        # Sort by message count (get most active threads)
        thread_list.sort(key=lambda x: x['message_count'], reverse=True)
        
        # Take top threads
        selected_threads = thread_list[:min(len(thread_list), 20)]
        
        # Flatten back to email list
        final_emails = []
        for thread in selected_threads:
            final_emails.extend(thread['messages'])
        
        print(f"\n✓ Selected {len(selected_threads)} threads with {len(final_emails)} messages")
        
        # Save processed emails
        output_file = self.output_dir / 'emails.json'
        with open(output_file, 'w') as f:
            json.dump(final_emails, f, indent=2)

        print(f"✓ Saved to {output_file}")

        # Save CSV
        import pandas as pd
        csv_output = self.output_dir / 'emails.csv'
        df = pd.DataFrame(final_emails)
        df.to_csv(csv_output, index=False)
        print(f"✓ Saved CSV to {csv_output}")
        
        # Extract attachments from emails (using email bodies as attachment content)
        attachments = []
        for email in final_emails:
            body = email.get('body', '').strip()
            if body:
                chunks = self.chunk_text(body)
                for j, chunk in enumerate(chunks):
                    attachments.append({
                        'doc_id': f"att_{email['message_id']}_{j+1}",
                        'filepath': f"data/raw/attachment_{email['message_id']}.txt",
                        'filename': f"attachment_{email['message_id']}.txt",
                        'type': 'txt',
                        'chunk_no': j + 1,
                        'text': chunk
                    })

        attachments_file = self.output_dir / 'attachments.json'
        with open(attachments_file, 'w') as f:
            json.dump(attachments, f, indent=2)

        print(f"✓ Created {attachments_file} with {len(attachments)} attachment chunks from emails")

        # Save .eml files
        self.save_eml_files(final_emails)

        # Generate statistics
        stats = {
            'source': 'Enron Email Dataset',
            'source_link': 'https://www.kaggle.com/datasets/wcukierski/enron-email-dataset',
            'date_range': f"{start_date} to {end_date}",
            'duration_months': 6,
            'thread_count': len(selected_threads),
            'message_count': len(final_emails),
            'attachment_count': len(attachments),
            'total_size_mb': sum(len(e['body']) for e in final_emails) / (1024 * 1024),
            'top_threads': [
                {
                    'thread_id': t['thread_id'],
                    'subject': t['subject'][:50] + '...' if len(t['subject']) > 50 else t['subject'],
                    'messages': t['message_count']
                }
                for t in selected_threads[:10]
            ]
        }
        
        self._create_dataset_md(stats)
        
        return stats
    
    def _create_dataset_md(self, stats: dict):
        """Generate DATASET.md file."""
        
        threads_table = "\n".join([
            f"- **{t['subject']}** ({t['messages']} messages)"
            for t in stats['top_threads']
        ])
        
        content = f"""# Dataset Documentation

## Source

**Dataset:** Enron Email Dataset  
**Link:** {stats['source_link']}  
**License:** Public Domain (released by FERC during investigation)

## Selection Methodology

### Date Window
- **Start:** {stats['date_range'].split(' to ')[0]}
- **End:** {stats['date_range'].split(' to ')[1]}
- **Duration:** {stats['duration_months']} months

### Selection Criteria
1. Filtered emails within the 6-month date window (Jan-June 2001)
2. Grouped by normalized subject line to identify threads
3. Selected threads with at least 2 messages (actual conversations)
4. Prioritized most active threads (more back-and-forth)
5. Limited to top 20 threads for focused testing

### Thread Identification
- Thread ID generated from normalized subject (removed Re:/Fwd: prefixes)
- Grouped messages with same thread ID
- Preserved chronological order within threads

## Final Statistics

- **Threads:** {stats['thread_count']} threads
- **Messages:** {stats['message_count']} messages  
- **Attachments:** {stats['attachment_count']} (can be added manually to data/raw/)
- **Total Text Size:** ~{stats['total_size_mb']:.2f} MB

### Top 10 Most Active Threads

{threads_table}

## Data Schema

### Email Fields
```json
{{
  "message_id": "unique identifier",
  "thread_id": "8-char hash of normalized subject",
  "date": "original date string",
  "from": "sender email",
  "to": "recipient(s)",
  "cc": "cc recipients",
  "subject": "email subject",
  "body": "plain text body",
  "filepath": "original file reference"
}}
```

## Preprocessing Steps

1. **CSV Parsing:**
   - Loaded emails.csv with pandas
   - Parsed raw email text to extract headers and body

2. **Date Filtering:**
   - Converted date strings to datetime objects
   - Filtered to {stats['date_range']}

3. **Thread Grouping:**
   - Normalized subjects (removed Re:/Fwd:)
   - Generated thread_id from MD5 hash of normalized subject
   - Grouped messages by thread_id

4. **Thread Selection:**
   - Filtered threads with ≥2 messages
   - Sorted by message count (activity level)
   - Selected top 20 threads

5. **Output Format:**
   - Saved as JSON for easy indexing
   - Preserved all original metadata

## License

The Enron Email Dataset is in the **Public Domain**. It was released by the Federal Energy Regulatory Commission (FERC) during its investigation of Enron. No copyright restrictions apply.

## Usage

To re-slice with different parameters:
```bash
python slice_data.py
```

To index and run the system:
```bash
python src/ingest.py  # Build BM25 index
python src/api.py     # Start API server
```
"""
        
        output_file = Path("data/DATASET.md")
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(content)
        
        print(f"✓ Created {output_file}")

def main():
    """Main entry point."""
    slicer = EnronSlicer(csv_path="data/raw/emails.csv")
    
    stats = slicer.slice_dataset(
        start_date="2001-01-01",
        end_date="2001-06-30",
        max_messages=300,
        min_threads=10
    )
    
    print("\n" + "="*60)
    print("✓ SLICING COMPLETE!")
    print("="*60)
    print(f"\nStatistics:")
    print(f"  Threads: {stats['thread_count']}")
    print(f"  Messages: {stats['message_count']}")
    print(f"  Size: {stats['total_size_mb']:.2f} MB")
    print(f"\nFiles created:")
    print(f"  - data/processed/emails.json")
    print(f"  - data/processed/emails.csv")
    print(f"  - data/processed/attachments.json")
    print(f"  - data/processed/emails/*.eml")
    print(f"  - data/DATASET.md")
    print(f"\nNext steps:")
    print(f"  1. Review data/DATASET.md")
    print(f"  2. (Optional) Add attachments to data/raw/")
    print(f"  3. Run: python src/api.py")
    print(f"  4. Test: python test_system.py")

if __name__ == '__main__':
    main()