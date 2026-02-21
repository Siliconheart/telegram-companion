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

# Load XTTS-v2 model
device = "cuda" if torch.cuda.is_available() else "cpu"
logger.info(f"Loading XTTS-v2 model on {device.upper()}...")

try:
    os.environ["COQUI_TOS_AGREED"] = "1"
    tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2")
    tts.to(device)
    
    # List of built-in speakers
    BUILTIN_SPEAKERS = [
        'Claribel Dervla', 'Daisy Studious', 'Gracie Wise', 'Tammie Ema',
        'Alison Dietlinde', 'Ana Florence', 'Annmarie Nele', 'Asya Anara',
        'Brenda Stern', 'Gitta Nikolina', 'Henriette Usha', 'Sofia Hellen',
        'Tammy Grit', 'Tanja Adelina', 'Vjollca Johnnie', 'Andrew Chipper',
        'Badr Odhiambo', 'Dionisio Schuyler', 'Royston Min', 'Viktor Eka',
        'Abrahan Mack', 'Adde Michal', 'Baldur Sanjin', 'Craig Gutsy',
        'Damien Black', 'Gilberto Mathias', 'Ilkin Urbano', 'Kazuhiko Atallah',
        'Ludvig Milivoj', 'Suad Qasim', 'Torcull Diarmuid', 'Viktor Menelaos',
        'Zacharie Aimilios', 'Nova Hogarth', 'Maja Ruoho', 'Uta Obando',
        'Lidiya Szekeres', 'Chandra MacFarland', 'Szofi Granger', 'Camilla Holmström',
        'Lilya Stainthorpe', 'Zofija Kendrick', 'Narelle Moon', 'Barbora MacLean',
        'Alexandra Hisakawa', 'Alma María', 'Rosemary Okafor', 'Ige Behringer',
        'Filip Traverse', 'Damjan Chapman', 'Wulf Carlevaro', 'Aaron Dreschner',
        'Kumar Dahl', 'Eugenio Mataracı', 'Ferran Simen', 'Xavier Hayasaka',
        'Luis Moray', 'Marcos Rudaski'
    ]
    
    logger.info(f"✅ XTTS-v2 loaded. Available speakers: {len(BUILTIN_SPEAKERS)}")
    
except Exception as e:
    logger.error(f"❌ Failed to load TTS: {e}")
    tts = None
    BUILTIN_SPEAKERS = []

class TTSRequest(BaseModel):
    text: str
    language: str = "en"
    voice: Optional[str] = None  # Speaker name

class TTSResponse(BaseModel):
    success: bool
    filename: Optional[str] = None
    error: Optional[str] = None
    language: Optional[str] = None
    voice_used: Optional[str] = None

@app.post("/synthesize", response_model=TTSResponse)
async def synthesize_speech(request: TTSRequest):
    """Convert text to speech with specified voice."""
    if tts is None:
        return TTSResponse(success=False, error="TTS model not loaded")
    
    try:
        # Generate unique filename
        audio_id = str(uuid.uuid4())
        filename = f"{audio_id}.wav"
        shared_file_path = f"/app/shared_audio/{filename}"
        
        # Map language codes
        lang_map = {
            'en': 'en', 'ru': 'ru', 'es': 'es', 'fr': 'fr',
            'de': 'de', 'it': 'it', 'pt': 'pt', 'pl': 'pl',
            'tr': 'tr', 'ar': 'ar', 'zh-cn': 'zh-cn',
            'ja': 'ja', 'ko': 'ko', 'hi': 'hi'
        }
        target_lang = lang_map.get(request.language.lower(), 'en')
        
        # Select voice
        speaker = request.voice if request.voice else "Ana Florence"
        
        logger.info(f"🎤 Synthesizing with voice '{speaker}' in {target_lang}: {request.text[:50]}...")
        
        # Generate speech
        tts.tts_to_file(
            text=request.text,
            speaker=speaker,
            language=target_lang,
            file_path=shared_file_path,
            split_sentences=True
        )
        
        logger.info(f"✅ Audio generated: {filename}")
        return TTSResponse(
            success=True,
            filename=filename,
            language=target_lang,
            voice_used=speaker
        )
        
    except Exception as e:
        logger.error(f"❌ TTS synthesis failed: {e}")
        return TTSResponse(success=False, error=str(e))

@app.get("/voices")
async def list_voices():
    """List all available voices."""
    return {
        "success": True,
        "voices": BUILTIN_SPEAKERS,
        "count": len(BUILTIN_SPEAKERS),
        "default": "Ana Florence"
    }

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy" if tts else "unhealthy",
        "device": device,
        "voices_loaded": len(BUILTIN_SPEAKERS) if tts else 0,
        "model": "XTTS-v2"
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
