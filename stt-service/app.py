from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
import logging
import os
import tempfile
import shutil
from faster_whisper import WhisperModel
import uuid
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(title="STT Service", version="1.0")

# Load Whisper model
MODEL_SIZE = os.getenv('WHISPER_MODEL', 'small')
DEVICE = os.getenv('STT_DEVICE', 'cuda')
COMPUTE_TYPE = "float16" if DEVICE == "cuda" else "int8"

logger.info(f"Loading Whisper {MODEL_SIZE} model on {DEVICE}...")
model = None

try:
    model = WhisperModel(
        MODEL_SIZE, 
        device=DEVICE, 
        compute_type=COMPUTE_TYPE,
        download_root="/app/models"#,
#        cpu_threads=4 if DEVICE == "cpu" else None,
#        num_workers=1
    )
    logger.info(f"✅ Whisper {MODEL_SIZE} loaded successfully on {DEVICE}")
    
except Exception as e:
    logger.error(f"❌ Failed to load Whisper: {e}")
    model = None

@app.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language: str = None,
    task: str = "transcribe"
):
    """
    Transcribe audio file to text without repetitions.
    """
    if model is None:
        raise HTTPException(status_code=503, detail="STT model not loaded")
    
    temp_path = None
    request_id = str(uuid.uuid4())[:8]
    
    try:
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix='.ogg') as tmp:
            shutil.copyfileobj(file.file, tmp)
            temp_path = tmp.name
        
        file_size = os.path.getsize(temp_path)
        logger.info(f"[{request_id}] Processing audio: {file_size} bytes")
        
        # FIXED PARAMETERS - No repetitions!
        segments, info = model.transcribe(
            temp_path,
            language=language,
            task=task,
            beam_size=1,              # Reduced from 5 to 1 - prevents multiple hypotheses
            best_of=1,                 # Reduced from 5 to 1 - single best hypothesis
            temperature=0.0,            # Zero temperature = deterministic output
            condition_on_previous_text=False,  # Prevents repeating previous text
            vad_filter=True,
            vad_parameters=dict(
                threshold=0.5,
                min_speech_duration_ms=250,
                min_silence_duration_ms=100,
                speech_pad_ms=400
            ),
            no_speech_threshold=0.6,    # Better silence detection
            compression_ratio_threshold=2.4,  # Avoids repetitive text
            log_prob_threshold=-1.0,    # Stricter threshold
        )
        
        # Collect results - with deduplication
        full_text = []
        last_text = ""
        
        for segment in segments:
            # Simple deduplication - skip if same as last
            if segment.text.strip() and segment.text.strip() != last_text:
                full_text.append(segment.text.strip())
                last_text = segment.text.strip()
        
        # Join with spaces
        final_text = " ".join(full_text)
        
        # Additional cleanup for common repetition patterns
        import re
        # Remove repeated phrases (e.g., "hello hello" -> "hello")
        final_text = re.sub(r'\b(\w+)(?:\s+\1\b)+', r'\1', final_text)
        
        logger.info(f"[{request_id}] ✅ Transcribed: {final_text[:100]}...")
        
        result = {
            "success": True,
            "text": final_text,
            "language": info.language,
            "language_probability": info.language_probability,
            "duration": info.duration,
            "segments_count": len(full_text)
        }
        
        return JSONResponse(content=result)
        
    except Exception as e:
        logger.error(f"[{request_id}] ❌ Transcription failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    
    finally:
        # Cleanup
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)
        await file.close()

@app.post("/transcribe_alt")
async def transcribe_audio_alt(
    file: UploadFile = File(...),
    language: str = None
):
    """
    Alternative transcription with different parameters (if needed).
    """
    if model is None:
        raise HTTPException(status_code=503, detail="STT model not loaded")
    
    temp_path = None
    
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix='.ogg') as tmp:
            shutil.copyfileobj(file.file, tmp)
            temp_path = tmp.name
        
        # Alternative parameters - even more conservative
        segments, info = model.transcribe(
            temp_path,
            language=language,
            beam_size=1,
            best_of=1,
            temperature=0.0,
            condition_on_previous_text=False,
            vad_filter=True,
            no_speech_threshold=0.5,
            compression_ratio_threshold=2.0,
            log_prob_threshold=-0.5,
        )
        
        # Simple concatenation
        text_parts = [segment.text.strip() for segment in segments if segment.text.strip()]
        final_text = " ".join(text_parts)
        
        return JSONResponse(content={
            "success": True,
            "text": final_text,
            "language": info.language,
            "segments": len(text_parts)
        })
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)
        await file.close()

@app.get("/languages")
async def supported_languages():
    return {
        "supported": True,
        "languages": [
            "en", "ru", "es", "fr", "de", "it", "pt", "pl", 
            "tr", "ar", "zh", "ja", "ko", "hi"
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

@app.get("/debug")
async def debug_info():
    """Debug endpoint to check model parameters."""
    return {
        "model_size": MODEL_SIZE,
        "device": DEVICE,
        "compute_type": COMPUTE_TYPE,
        "model_loaded": model is not None,
        "current_params": {
            "beam_size": 1,
            "best_of": 1,
            "temperature": 0.0,
            "condition_on_previous_text": False
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
