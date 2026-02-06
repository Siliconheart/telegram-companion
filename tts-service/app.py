from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import torch
from TTS.api import TTS
import tempfile
import os
import logging
import uuid
from typing import Optional

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="TTS Service", version="1.0")

# Check license acceptance
if not os.environ.get("COQUI_TOS_AGREED"):
    logger.warning(
        "⚠️ COQUI_TOS_AGREED environment variable not set.\n"
        "Add COQUI_TOS_AGREED=1 to accept Coqui's CPML license.\n"
        "See: https://coqui.ai/cpml"
    )
    # You could exit here if strict: sys.exit(1)

# Load XTTS-v2 model
logger.info("Loading XTTS-v2 model...")
try:
    # Check if GPU is available
    device = "cuda" if torch.cuda.is_available() else "cpu"
    logger.info(f"Using device: {device}")
    
    # Initialize TTS with XTTS-v2
    tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2")
    tts.to(device)  # Move to GPU if available
    
    logger.info("✅ XTTS-v2 model loaded successfully")
    
    # Test synthesis
    test_text = "TTS service is ready."
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
        test_path = f.name
        tts.tts_to_file(text=test_text, file_path=test_path, language="en", speaker="Ana Florence")
        os.unlink(test_path)
    logger.info("✅ Test synthesis successful")
    
except Exception as e:
    logger.error(f"❌ Failed to load TTS model: {e}")
    tts = None

class TTSRequest(BaseModel):
    text: str
    language: str = "en"
    voice: Optional[str] = None  # Path to reference audio for voice cloning

class TTSResponse(BaseModel):
    success: bool
    filename: Optional[str] = None
    error: Optional[str] = None
    language: Optional[str] = None

@app.post("/synthesize", response_model=TTSResponse)
async def synthesize_speech(request: TTSRequest):
    """Convert text to speech."""
    if tts is None:
        return TTSResponse(
            success=False, 
            error="TTS model not loaded. Check COQUI_TOS_AGREED=1 and logs."
        )
    
    try:
        # Validate text
        if not request.text or len(request.text.strip()) == 0:
            return TTSResponse(success=False, error="Empty text")
        
        # Generate unique filename
        import uuid
        audio_id = str(uuid.uuid4())
        filename = f"{audio_id}.wav"
        
        # Path INSIDE the shared volume (both containers see this same path)
        shared_file_path = f"/app/shared_audio/{filename}"
        
        # Map language codes to XTTS language codes
        lang_map = {
            'en': 'en',
            'ru': 'ru',
            'es': 'es',
            'fr': 'fr',
            'de': 'de',
            'it': 'it',
            'pt': 'pt',
            'pl': 'pl',
            'tr': 'tr',
            'ar': 'ar',
            'zh-cn': 'zh-cn',
            'ja': 'ja',
            'ko': 'ko',
            'hi': 'hi'
        }
        
        target_lang = lang_map.get(request.language.lower(), 'en')
        
        logger.info(f"🎤 Synthesizing: '{request.text[:50]}...' in {target_lang}")
        
        # Generate speech
        tts.tts_to_file(
            text=request.text,
            speaker="Ana Florence",  # Built-in speaker
            # speaker_wav=request.voice,  # None for default voice
            language=target_lang,
            file_path=shared_file_path,  # Write directly to shared location
            split_sentences=True
        )
        
        logger.info(f"✅ Audio generated: {shared_file_path} ({os.path.getsize(shared_file_path)} bytes)")

        return TTSResponse(
            success=True,
            filename=filename,  # Just the filename, not full path
#            audio_path=output_path,
            language=target_lang
        )
        
    except Exception as e:
        logger.error(f"❌ TTS synthesis failed: {e}", exc_info=True)
        return TTSResponse(success=False, error=str(e))

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    gpu_info = "none"
    if torch.cuda.is_available():
        gpu_info = f"{torch.cuda.get_device_name(0)} ({torch.cuda.get_device_properties(0).total_memory / 1e9:.1f}GB)"
    
    return {
        "status": "healthy" if tts is not None else "unhealthy",
        "model_loaded": tts is not None,
        "device": "cuda" if torch.cuda.is_available() else "cpu",
        "gpu_info": gpu_info,
        "license_accepted": bool(os.environ.get("COQUI_TOS_AGREED")),
        "model": "XTTS-v2"
    }

@app.get("/voices")
async def list_voices():
    """List available voices/languages."""
    return {
        "supported_languages": [
            "en", "ru", "es", "fr", "de", "it", "pt", "pl", 
            "tr", "ar", "zh-cn", "ja", "ko", "hi"
        ],
        "default_voices": ["default"],
        "custom_voices": "Provide path to reference audio in 'voice' field",
        "license": "CPML (accepted via COQUI_TOS_AGREED=1)"
    }

@app.delete("/cleanup/{filename}")
async def cleanup_file(filename: str):
    """Clean up generated audio files."""
    try:
        filepath = os.path.join(tempfile.gettempdir(), filename)
        if os.path.exists(filepath):
            os.unlink(filepath)
            return {"success": True, "message": f"Deleted {filename}"}
        return {"success": False, "error": "File not found"}
    except Exception as e:
        return {"success": False, "error": str(e)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
