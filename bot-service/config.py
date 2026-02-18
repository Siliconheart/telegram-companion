import os
from dotenv import load_dotenv

load_dotenv()  # Loads variables from a .env file if present

class Config:
    """Configuration from environment variables."""
    # Telegram Bot Token from @BotFather - REQUIRED
    BOT_TOKEN = os.getenv('BOT_TOKEN')
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable is not set. Please set it in your .env file or Docker environment.")

    # Ollama Service URL (default is the service name in Docker Compose)
    OLLAMA_URL = os.getenv('OLLAMA_URL', 'http://llm-service:11434')
    
    # Database connection string for PostgreSQL (default uses the Docker Compose service)
    DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql://db_user:db_pass@database:5432/bot_db')

    # Model to use (must be pulled in the Ollama container)
    MODEL_NAME = os.getenv('MODEL_NAME', 'llama3.1:8b')
    
    # Voice settings
    TTS_SERVICE_URL = os.getenv('TTS_SERVICE_URL', 'http://tts-service:8000')
    DEFAULT_VOICE_LANGUAGE = os.getenv('DEFAULT_VOICE_LANGUAGE', 'en')
    VOICE_ENABLED = os.getenv('VOICE_ENABLED', 'false').lower() == 'true'
    
    # STT Settings
    STT_SERVICE_URL = os.getenv('STT_SERVICE_URL', 'http://stt-service:8001')
    WHISPER_MODEL = os.getenv('WHISPER_MODEL', 'small')
    STT_DEVICE = os.getenv('STT_DEVICE', 'cuda')
    