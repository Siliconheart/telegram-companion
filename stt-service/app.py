from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
import logging
import os
import tempfile
import shutil
from faster_whisper import WhisperModel

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="STT Service", version="1.0")

# Load Whisper model
# Options: tiny, base, small, medium, large-v3
# small is good balance of speed/accuracy (~2GB VRAM)
MODEL_SIZE = os.getenv('WHISPER_MODEL', 'small')
DEVICE = os.getenv('STT_DEVICE', 'cuda')  # "cuda" or "cpu"
COMPUTE_TYPE = "float16" if DEVICE == "cuda" else "int8"

logger.info(f"Loading Whisper {MODEL_SIZE} model on {DEVICE}...")
try:
    model = WhisperModel(
        MODEL_SIZE, 
        device=DEVICE, 
        compute_type=COMPUTE_TYPE,
        download_root="/app/models"  # Cache models
    )
    logger.info(f"✅ Whisper {MODEL_SIZE} loaded successfully on {DEVICE}")
except Exception as e:
    logger.error(f"❌ Failed to load Whisper: {e}")
    model = None

@app.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language: str = None,  # Optional: specify language code (e.g., 'ru', 'en')
    task: str = "transcribe"  # "transcribe" or "translate"
):
    """
    Transcribe audio file to text.
    
    Args:
        file: Audio file (Telegram voice message)
        language: Optional language code (auto-detected if not provided)
        task: "transcribe" or "translate" (translate to English)
    
    Returns:
        JSON with transcribed text and metadata
    """
    if model is None:
        raise HTTPException(status_code=503, detail="STT model not loaded")
    
    temp_path = None
    try:
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix='.ogg') as tmp:
            shutil.copyfileobj(file.file, tmp)
            temp_path = tmp.name
        
        logger.info(f"Processing audio file: {file.filename}, size: {os.path.getsize(temp_path)} bytes")
        
        # Transcribe
        segments, info = model.transcribe(
            temp_path,
            language=language,
            task=task,
            beam_size=5,
            best_of=5,
            temperature=0.0,
            condition_on_previous_text=True,
            vad_filter=True,  # Voice Activity Detection
            vad_parameters=dict(
                threshold=0.5,
                min_speech_duration_ms=250,
                min_silence_duration_ms=100
            )
        )
        
        # Collect results
        result = {
            "success": True,
            "text": "",
            "segments": [],
            "language": info.language,
            "language_probability": info.language_probability,
            "duration": info.duration
        }
        
        full_text = []
        for segment in segments:
            full_text.append(segment.text)
            result["segments"].append({
                "start": segment.start,
                "end": segment.end,
                "text": segment.text
            })
        
        result["text"] = " ".join(full_text)
        
        logger.info(f"✅ Transcribed: {result['text'][:100]}... (lang: {info.language}, prob: {info.language_probability:.2f})")
        
        return JSONResponse(content=result)
        
    except Exception as e:
        logger.error(f"❌ Transcription failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
    finally:
        # Cleanup
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)
        await file.close()

@app.get("/languages")
async def supported_languages():
    """Get languages supported by Whisper."""
    return {
        "supported": True,
        "languages": [
            "en", "zh", "de", "es", "ru", "ko", "fr", "ja", "pt", 
            "tr", "pl", "ca", "nl", "ar", "sv", "it", "id", "hi", 
            "fi", "vi", "he", "uk", "el", "ms", "cs", "ro", "da", 
            "hu", "ta", "no", "th", "ur", "hr", "bg", "lt", "la", 
            "mi", "ml", "cy", "sk", "te", "fa", "lv", "bn", "sr", 
            "az", "sl", "kn", "et", "mk", "br", "eu", "is", "hy", 
            "ne", "mn", "bs", "kk", "sq", "sw", "gl", "mr", "pa", 
            "si", "km", "sn", "yo", "so", "af", "oc", "ka", "be", 
            "tg", "sd", "gu", "am", "yi", "lo", "uz", "fo", "ht", 
            "ps", "tk", "nn", "mt", "sa", "lb", "my", "bo", "tl", 
            "mg", "as", "tt", "haw", "ln", "ha", "ba", "jw", "su"
        ]
    }

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy" if model else "unhealthy",
        "model": MODEL_SIZE,
        "device": DEVICE,
        "model_loaded": model is not None
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
