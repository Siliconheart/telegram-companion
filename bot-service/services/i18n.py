import json
import os
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

class I18nService:
    """Internationalization service for the bot."""
    
    def __init__(self, locales_dir: str = None):
        if locales_dir is None:
            locales_dir = os.path.join(os.path.dirname(__file__), '..', 'locales')
        
        self.locales_dir = locales_dir
        self.translations: Dict[str, Dict[str, Any]] = {}
        self.supported_languages = ['en', 'ru']
        
        self._load_translations()
    
    def _load_translations(self):
        """Load all translation files."""
        for lang in self.supported_languages:
            file_path = os.path.join(self.locales_dir, f"{lang}.json")
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    self.translations[lang] = json.load(f)
                logger.info(f"Loaded translations for: {lang}")
            except Exception as e:
                logger.error(f"Failed to load {lang} translations: {e}")
                self.translations[lang] = {}
    
    def get(self, key: str, lang: str = 'en', **kwargs) -> str:
        """
        Get a translated string by dot-notation key.
        
        Example:
            i18n.get('commands.start.welcome', lang='ru', user_name='Alex')
        """
        # Fallback to English if language not supported
        if lang not in self.supported_languages:
            lang = 'en'
        
        # Navigate through nested dictionaries
        keys = key.split('.')
        value = self.translations.get(lang, {})
        
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k, {})
            else:
                # Key not found, try English fallback
                return self._get_fallback(key, **kwargs)
        
        if not isinstance(value, str):
            logger.warning(f"Translation key '{key}' returned non-string value for {lang}")
            return self._get_fallback(key, **kwargs)
        
        # Format with kwargs
        try:
            return value.format(**kwargs)
        except KeyError as e:
            logger.error(f"Missing format key {e} in translation '{key}' for {lang}")
            return self._get_fallback(key, **kwargs)
        except Exception as e:
            logger.error(f"Error formatting translation '{key}': {e}")
            return self._get_fallback(key, **kwargs)
    
    def _get_fallback(self, key: str, **kwargs) -> str:
        """Get English fallback for missing translation."""
        # Try English
        keys = key.split('.')
        value = self.translations.get('en', {})
        
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k, {})
            else:
                return f"[Missing translation: {key}]"
        
        if isinstance(value, str):
            try:
                return value.format(**kwargs)
            except:
                pass
        
        return f"[Missing translation: {key}]"
    
    def get_system_prompt(self, language: str, companion_name: str, 
                          characteristics: str, communication_style: str,
                          forbidden_phrases: str, user_info: str) -> str:
        """
        Get language-appropriate system prompt for the LLM.
        
        Args:
            language: Target language code ('en', 'ru', etc.)
            companion_name: Name of the companion
            characteristics: Companion personality traits
            communication_style: How the companion speaks
            forbidden_phrases: Phrases to avoid
            user_info: Information about the user
        """
        if language not in self.supported_languages:
            language = 'en'
        
        # Get the prompt template from locale
        return self.get(
            'system_prompts.default',
            lang=language,
            companion_name=companion_name,
            characteristics=characteristics,
            communication_style=communication_style,
            forbidden_phrases=forbidden_phrases,
            user_info=user_info
        )
    
    def get_short_prompt(self, language: str, companion_name: str,
                         characteristics: str, communication_style: str,
                         forbidden_phrases: str, user_info: str) -> str:
        """Get a shorter version of the system prompt."""
        if language not in self.supported_languages:
            language = 'en'
        
        return self.get(
            'system_prompts.short',
            lang=language,
            companion_name=companion_name,
            characteristics=characteristics,
            communication_style=communication_style,
            forbidden_phrases=forbidden_phrases,
            user_info=user_info
        )
    
    def get_user_language(self, update, user_id: int = None) -> str:
        """
        Get user's preferred language:
        1. First check database (if user_id provided)
        2. Then fallback to Telegram language_code
        3. Finally default to 'en'
        """
        # 1. Try database first if user_id provided
        if user_id:
            from services.database import get_user_language as get_db_lang
            db_lang = get_db_lang(user_id)
            if db_lang and db_lang in self.supported_languages:
                logger.debug(f"Using database language for user {user_id}: {db_lang}")
                return db_lang
    
        # 2. Fallback to Telegram language
        if update and update.effective_user:
            user = update.effective_user
            telegram_lang = user.language_code if user and user.language_code else 'en'
        
            # Map to supported languages
            if telegram_lang.startswith('ru'):
                mapped_lang = 'ru'
            else:
                mapped_lang = 'en'
        
            logger.debug(f"Using Telegram language for user: {mapped_lang}")
            return mapped_lang
    
        # 3. Default
        logger.debug("No language found, defaulting to 'en'")
        return 'en'
    
# Singleton instance
i18n = I18nService()
