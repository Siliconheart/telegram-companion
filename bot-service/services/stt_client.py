import logging
import requests
from config import Config

logger = logging.getLogger(__name__)

class STTClient:
    """Client for Speech-to-Text service."""
    
    def __init__(self):
        self.base_url = Config.STT_SERVICE_URL
    
    async def transcribe(self, audio_file_path: str, language: str = None) -> dict:
        """
        Transcribe audio file to text.
        
        Args:
            audio_file_path: Path to audio file
            language: Optional language hint (e.g., 'ru', 'en')
        
        Returns:
            Dict with transcription results or error
        """
        try:
            with open(audio_file_path, 'rb') as f:
                files = {'file': ('audio.ogg', f, 'audio/ogg')}
                params = {}
                if language:
                    params['language'] = language
                
                response = requests.post(
                    f"{self.base_url}/transcribe",
                    files=files,
                    params=params,
                    timeout=30
                )
                
                if response.status_code == 200:
                    result = response.json()
                    logger.info(f"✅ Transcription successful: {result.get('text', '')[:100]}...")
                    return result
                else:
                    logger.error(f"❌ STT service error: {response.status_code} - {response.text}")
                    return {"success": False, "error": f"HTTP {response.status_code}"}
                    
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ STT connection error: {e}")
            return {"success": False, "error": str(e)}
        except Exception as e:
            logger.error(f"❌ STT processing error: {e}")
            return {"success": False, "error": str(e)}
    
    async def health_check(self) -> bool:
        """Check if STT service is healthy."""
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            return response.status_code == 200
        except:
            return False

# Singleton instance
stt_client = STTClient()
