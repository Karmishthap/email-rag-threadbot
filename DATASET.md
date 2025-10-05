# Dataset Documentation

## Source

**Dataset:** Enron Email Dataset  
**Link:** https://www.kaggle.com/datasets/wcukierski/enron-email-dataset  
**License:** Public Domain (released by FERC during investigation)

## Selection Methodology

### Date Window
- **Start:** 2001-01-01
- **End:** 2001-06-30
- **Duration:** 6 months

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

- **Threads:** 20 threads
- **Messages:** 180 messages  
- **Attachments:** 298 (can be added manually to data/raw/)
- **Total Text Size:** ~0.17 MB

### Top 10 Most Active Threads

- **** (100 messages)
- **Re:** (18 messages)
- **Re: Request from Steve Kean** (6 messages)
- **Re: The Stage** (5 messages)
- **Re: Resume** (5 messages)
- **Re: This morning's Commission meeting delayed** (4 messages)
- **Re: Western Wholesale Activities - Gas & Power Con...** (4 messages)
- **RE: Presentation to Trading Track A&A** (4 messages)
- **Re: 2- SURVEY - PHILLIP ALLEN** (3 messages)
- **4-URGENT - OWA Please print this now.** (3 messages)

## Data Schema

### Email Fields
```json
{
  "message_id": "unique identifier",
  "thread_id": "8-char hash of normalized subject",
  "date": "original date string",
  "from": "sender email",
  "to": "recipient(s)",
  "cc": "cc recipients",
  "subject": "email subject",
  "body": "plain text body",
  "filepath": "original file reference"
}
```

## Preprocessing Steps

1. **CSV Parsing:**
   - Loaded emails.csv with pandas
   - Parsed raw email text to extract headers and body

2. **Date Filtering:**
   - Converted date strings to datetime objects
   - Filtered to 2001-01-01 to 2001-06-30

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
