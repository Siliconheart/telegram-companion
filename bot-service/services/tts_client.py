import logging
import requests
import os
from config import Config

logger = logging.getLogger(__name__)

class TTSClient:
    def __init__(self):
        self.base_url = Config.TTS_SERVICE_URL
        self.enabled = Config.VOICE_ENABLED
        self.shared_dir = "/app/shared_audio"
        os.makedirs(self.shared_dir, exist_ok=True)
    
    async def synthesize(self, text: str, voice: str = None, language: str = 'en') -> str:
        """
        Convert text to speech using specified voice.
        
        Args:
            text: Text to synthesize
            voice: Speaker name (e.g., 'Ana Florence', 'Nova Hogarth')
            language: Language code
        
        Returns:
            Path to audio file or None
        """
        if not self.enabled:
            return None
        
        try:
            # Prepare payload with voice
            payload = {
                "text": text,
                "language": language
            }
            
            if voice:
                payload["voice"] = voice
                logger.info(f"Using voice: {voice}")
            
            # Request TTS generation
            response = requests.post(
                f"{self.base_url}/synthesize",
                json=payload,
                timeout=60
            )
            
            if response.status_code == 200:
                result = response.json()
                
                if result.get('success'):
                    filename = result.get('filename')
                    if filename:
                        # File is in shared volume
                        shared_file_path = os.path.join(self.shared_dir, filename)
                        
                        if os.path.exists(shared_file_path):
                            logger.info(f"Audio ready at: {shared_file_path}")
                            return shared_file_path
                        else:
                            logger.error(f"File not found: {shared_file_path}")
            
            logger.error(f"TTS failed: {result.get('error')}")
            return None
            
        except Exception as e:
            logger.error(f"TTS error: {e}")
            return None
    
    async def list_voices(self) -> dict:
        """Get available voices from TTS service."""
        try:
            response = requests.get(f"{self.base_url}/voices", timeout=5)
            if response.status_code == 200:
                return response.json()
        except:
            pass
        return {"voices": []}
    
    async def cleanup(self, filename: str):
        """Clean up audio file."""
        try:
            filepath = os.path.join(self.shared_dir, filename)
            if os.path.exists(filepath):
                os.unlink(filepath)
        except Exception as e:
            logger.warning(f"Cleanup failed: {e}")

# Singleton instance
tts_client = TTSClient()
