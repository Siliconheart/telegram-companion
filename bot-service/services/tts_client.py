import logging
import requests
import tempfile
import os
from config import Config

class TTSClient:
    def __init__(self):
        self.base_url = Config.TTS_SERVICE_URL
        self.enabled = Config.VOICE_ENABLED
        self.shared_dir = "/app/shared_audio"  # Same path as in docker-compose
        os.makedirs(self.shared_dir, exist_ok=True)
    
    async def synthesize(self, text: str, language: str = None) -> str:
        """
        Convert text to speech using TTS service.
        Returns path to audio file or None if failed.
        """
        if not self.enabled:
            logging.debug("TTS is disabled")
            return None
        
        if not text or len(text.strip()) == 0:
            logging.warning("Empty text for TTS")
            return None
        
        try:
            # Prepare request
            payload = {
                "text": text,
                "language": language or Config.DEFAULT_VOICE_LANGUAGE
            }
            
            logging.info(f"Sending TTS request: {text[:50]}... in {payload['language']}")
            
            # Call TTS service
            response = requests.post(
                f"{self.base_url}/synthesize",
                json=payload,
                timeout=60  # TTS can take time
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get('success'):
                    filename = result.get('filename')
                    if filename:
                        # 2. File is ALREADY in shared volume - just construct the path
                        shared_file_path = os.path.join(self.shared_dir, filename)
                        
                        # Verify file exists (TTS service created it)
                        if os.path.exists(shared_file_path):
                            logging.info(f"Audio ready at shared path: {shared_file_path}")
                            return shared_file_path
                        else:
                            logging.error(f"File not found in shared volume: {shared_file_path}")
            
            return None
            
        except Exception as e:
            logging.error(f"TTS error: {e}")
            return None
    
    async def cleanup(self, filename: str):
        """Clean up audio file from shared volume."""
        try:
            filepath = os.path.join(self.shared_dir, filename)
            if os.path.exists(filepath):
                os.unlink(filepath)
                logging.info(f"Cleaned up audio file: {filename}")
        except Exception as e:
            logging.warning(f"Could not cleanup {filename}: {e}")
    
    async def check_health(self) -> bool:
        """Check if TTS service is healthy."""
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            return response.status_code == 200 and response.json().get('status') == 'healthy'
        except:
            return False

# Singleton instance
tts_client = TTSClient()
