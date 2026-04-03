# Call Center Compliance API

## Description

An intelligent call center analytics system that processes voice recordings in Hindi (Hinglish) and Tamil (Tanglish). The system transcribes audio using Groq's Whisper model, then performs multi-stage NLP analysis using LLaMA 3.3-70B to extract compliance metrics, payment intent, rejection reasons, sentiment, and keywords. Transcripts are indexed into ChromaDB for semantic search and retrieval.

## Tech Stack

- **Framework:** FastAPI (Python)
- **Speech-to-Text:** Groq Whisper (`whisper-large-v3`)
- **LLM Analysis:** Groq LLaMA (`llama-3.3-70b-versatile`)
- **Vector Storage:** ChromaDB (persistent local store)
- **Key Libraries:** `groq`, `fastapi`, `uvicorn`, `chromadb`, `python-dotenv`

## Setup Instructions

1. **Clone the repository**
   ```bash
   git clone https://github.com/kalpesh147/call-center-compliance.git
   cd call-center-compliance
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set environment variables**
   ```bash
   cp .env.example .env
   # Edit .env and fill in your GROQ_API_KEY and API_SECRET_KEY
   ```

4. **Run the application**
   ```bash
   uvicorn src.main:app --host 0.0.0.0 --port 8000
   ```

5. **Test the API**
   ```bash
   curl -X POST https://your-domain.com/api/call-analytics \
     -H "Content-Type: application/json" \
     -H "x-api-key: YOUR_API_SECRET_KEY" \
     -d '{
       "language": "Tamil",
       "audioFormat": "mp3",
       "audioBase64": "<base64-encoded-mp3>"
     }'
   ```

## Approach

### Pipeline

```
MP3 (Base64) → Groq Whisper STT → LLaMA 3.3-70b NLP → Validation Layer → JSON Response
                                                                  ↓
                                                            ChromaDB Index
```

1. **Transcription:** The Base64-encoded MP3 is decoded and sent to Groq's `whisper-large-v3` model with a language-specific hint (`hi` for Hinglish, `ta` for Tanglish). A domain-specific prompt improves recognition of education and finance terminology used in GUVI calls.

2. **NLP Analysis:** The transcript is passed to `llama-3.3-70b-versatile` with a structured prompt that enforces strict JSON output — covering SOP validation, payment categorisation, rejection reason, sentiment, summary, and keywords.

3. **Validation Layer:** A deterministic post-processing step recomputes `complianceScore` and `adherenceStatus` from the raw boolean SOP fields — ensuring the LLM cannot hallucinate an incorrect compliance score.

4. **Vector Storage:** Each transcript is stored in a persistent ChromaDB collection with language metadata, enabling semantic search across historical calls.

## API Reference

### `POST /api/call-analytics`

**Headers:**
| Key | Value |
|-----|-------|
| `Content-Type` | `application/json` |
| `x-api-key` | Your secret API key |

**Request Body:**
```json
{
  "language": "Tamil",
  "audioFormat": "mp3",
  "audioBase64": "SUQzBAAAAAAAI1RTU0UAAAAP..."
}
```

**Response:**
```json
{
  "status": "success",
  "language": "Tamil",
  "transcript": "...",
  "summary": "...",
  "sop_validation": {
    "greeting": true,
    "identification": false,
    "problemStatement": true,
    "solutionOffering": true,
    "closing": true,
    "complianceScore": 0.8,
    "adherenceStatus": "NOT_FOLLOWED",
    "explanation": "..."
  },
  "analytics": {
    "paymentPreference": "EMI",
    "rejectionReason": "NONE",
    "sentiment": "Positive"
  },
  "keywords": ["GUVI", "EMI", "Data Science", "placement", "course fee"]
}
```

**Error Responses:**
| Status | Meaning |
|--------|---------|
| `401` | Missing or invalid API key |
| `400` | Invalid Base64 audio data |
| `500` | Transcription or analysis failure |

## Project Structure

```
call-center-compliance/
├── README.md
├── requirements.txt
├── .env.example
├── src/
│   └── main.py
└── chroma_db/       # Auto-created on first run (persistent vector store)
```

## AI Tools Used

- **Groq Whisper (`whisper-large-v3`)** — Core speech-to-text engine for transcribing Hindi (Hinglish) and Tamil (Tanglish) audio
- **Groq LLaMA (`llama-3.3-70b-versatile`)** — Core NLP engine for SOP validation, payment classification, sentiment analysis, and keyword extraction
- **Claude (Anthropic)** — Used as a development assistant for code review, debugging, and deployment guidance

## Known Limitations

- Free tier on Render spins down after inactivity — first request after idle period may take up to 50 seconds to respond
- ChromaDB is a local persistent store, not a hosted vector database — data does not persist across Render redeploys
- LLM inference may occasionally vary on highly ambiguous or noisy audio transcripts
- No Celery async queue implemented — audio processing is synchronous per request
