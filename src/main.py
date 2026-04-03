import base64, os, json
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from groq import Groq
from dotenv import load_dotenv
import chromadb

load_dotenv()

app = FastAPI(title="Call Center Compliance API")
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
API_SECRET_KEY = os.getenv("API_SECRET_KEY", "sk_track3_987654321")

chroma_client = chromadb.PersistentClient(path="./chroma_db")
collection = chroma_client.get_or_create_collection("transcripts")

class CallRequest(BaseModel):
    language: str
    audioFormat: str
    audioBase64: str

def transcribe_audio(audio_bytes: bytes, language: str) -> str:
    lang = language.lower()
    if "hindi" in lang or "hinglish" in lang:
        lang_code = "hi"
    else:
        lang_code = "ta"
    transcription = client.audio.transcriptions.create(
        file=("audio.mp3", audio_bytes, "audio/mp3"),
        model="whisper-large-v3",
        language=lang_code,
        prompt="This is a sales call from GUVI Institution India. Topics include Data Science courses, EMI payment options, course fees, placement support, IIT Madras, HCL, career transition, Python, machine learning.",
        response_format="text"
    )
    return str(transcription).strip()

def analyze_transcript(transcript: str, language: str) -> dict:
    prompt = f"""You are an expert call center compliance analyst for GUVI Institution (HCL-backed edtech company in India).

Analyze this transcript and return ONLY a valid JSON object. No markdown. No explanation. Just JSON.

Transcript:
{transcript}

Language: {language}

Return EXACTLY this JSON structure:
{{
  "summary": "2-3 sentence summary mentioning who called, what was discussed (course/fee/EMI), and how call ended",
  "sop_validation": {{
    "greeting": true or false,
    "identification": true or false,
    "problemStatement": true or false,
    "solutionOffering": true or false,
    "closing": true or false,
    "complianceScore": number between 0.0 and 1.0,
    "adherenceStatus": "FOLLOWED" if all 5 are true otherwise "NOT_FOLLOWED",
    "explanation": "which SOP steps were followed and which were missed"
  }},
  "analytics": {{
    "paymentPreference": "EMI" or "FULL_PAYMENT" or "PARTIAL_PAYMENT" or "DOWN_PAYMENT" or "NONE",
    "rejectionReason": "HIGH_INTEREST" or "BUDGET_CONSTRAINTS" or "ALREADY_PAID" or "NOT_INTERESTED" or "NONE",
    "sentiment": "Positive" or "Negative" or "Neutral"
  }},
  "keywords": ["8 to 10 keywords from the transcript"]
}}

STRICT RULES:
- complianceScore = (number of true booleans) / 5
- adherenceStatus = "FOLLOWED" ONLY if ALL 5 are true
- paymentPreference MUST be one of the 5 allowed values
- rejectionReason MUST be one of the 5 allowed values
- Return ONLY raw JSON, no markdown, no backticks"""

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1,
        max_tokens=1200
    )
    raw = response.choices[0].message.content.strip()
    if "```" in raw:
        parts = raw.split("```")
        for part in parts:
            part = part.strip()
            if part.startswith("json"):
                part = part[4:].strip()
            if part.startswith("{"):
                raw = part
                break
    return json.loads(raw.strip())

def validate_response(analysis: dict) -> dict:
    allowed_payment = {"EMI", "FULL_PAYMENT", "PARTIAL_PAYMENT", "DOWN_PAYMENT", "NONE"}
    allowed_rejection = {"HIGH_INTEREST", "BUDGET_CONSTRAINTS", "ALREADY_PAID", "NOT_INTERESTED", "NONE"}
    allowed_sentiment = {"Positive", "Negative", "Neutral"}

    analytics = analysis.get("analytics", {})
    if analytics.get("paymentPreference") not in allowed_payment:
        analytics["paymentPreference"] = "NONE"
    if analytics.get("rejectionReason") not in allowed_rejection:
        analytics["rejectionReason"] = "NONE"
    if analytics.get("sentiment") not in allowed_sentiment:
        analytics["sentiment"] = "Neutral"

    sop = analysis.get("sop_validation", {})
    sop_fields = ["greeting", "identification", "problemStatement", "solutionOffering", "closing"]
    true_count = sum(1 for f in sop_fields if sop.get(f) is True)
    sop["complianceScore"] = round(true_count / 5, 1)
    sop["adherenceStatus"] = "FOLLOWED" if true_count == 5 else "NOT_FOLLOWED"
    return analysis

@app.post("/api/call-analytics")
async def call_analytics(
    request: CallRequest,
    x_api_key: str = Header(None)
):
    if x_api_key != API_SECRET_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized")
    try:
        audio_bytes = base64.b64decode(request.audioBase64)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 audio data")
    try:
        transcript = transcribe_audio(audio_bytes, request.language)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")
    if not transcript:
        raise HTTPException(status_code=500, detail="Transcription returned empty result")
    try:
        analysis = analyze_transcript(transcript, request.language)
        analysis = validate_response(analysis)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
    try:
        collection.add(
            documents=[transcript],
            ids=[str(abs(hash(transcript)))],
            metadatas=[{"language": request.language}]
        )
    except Exception:
        pass
    return {
        "status": "success",
        "language": request.language,
        "transcript": transcript,
        "summary": analysis.get("summary", ""),
        "sop_validation": analysis.get("sop_validation", {}),
        "analytics": analysis.get("analytics", {}),
        "keywords": analysis.get("keywords", [])
    }

@app.get("/")
def health():
    return {"status": "Call Center Compliance API is running"}