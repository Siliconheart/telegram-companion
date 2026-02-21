import re
import logging
import unicodedata

logger = logging.getLogger(__name__)

class TextSanitizer:
    """Sanitize text for TTS engines."""
    
    # Emoji pattern (matches most common emojis)
    EMOJI_PATTERN = re.compile(
        "["
        "\U0001F600-\U0001F64F"  # emoticons
        "\U0001F300-\U0001F5FF"  # symbols & pictographs
        "\U0001F680-\U0001F6FF"  # transport & map symbols
        "\U0001F1E0-\U0001F1FF"  # flags (iOS)
        "\U00002702-\U000027B0"  # dingbats
        "\U000024C2-\U0001F251"  # enclosed characters
        "\U0001F900-\U0001F9FF"  # supplemental symbols
        "\U0001FA70-\U0001FAFF"  # symbols and pictographs extended
        "\U0001F004-\U0001F0CF"  # other symbols
        "\U0001F170-\U0001F251"  # enclosed alphanumeric
        "]+",
        flags=re.UNICODE
    )
    
    # Pattern to detect actions in asterisks
    ACTION_PATTERN = re.compile(r'\*([^*]+)\*')
    
    # Special characters that XTTS might struggle with - PRESERVE EMOTIONAL ONES!
    SPECIAL_CHARS = {
        '@': ' ',
        '#': ' hashtag ',
        '$': ' dollar ',
        '%': ' percent ',
        '&': ' and ',
        '*': '',  # Remove standalone asterisks
        '+': ' plus ',
        '=': ' equals ',
        '\\': ' backslash ',
        '|': ' pipe ',
        '~': ' about ',
        '`': ' backtick ',
        '^': ' caret ',
        '©': ' copyright ',
        '®': ' registered ',
        '™': ' trademark ',
        '°': ' degrees ',
        '•': ' bullet ',
        '—': ' - ',   # em dash to hyphen
        '–': ' - ',   # en dash to hyphen
        # REMOVED: '!', '?', '.' from being stripped - these are emotional!
    }
    
    # Punctuation to PRESERVE for TTS (adds emotional tone)
    PRESERVE_PUNCTUATION = {'!', '?', '.', ',', ':', ';', '"', "'", '(', ')'}
    
    # Punctuation handling for better TTS flow
    PAUSE_MARKERS = {
        '...': '... ',  # Keep ellipsis but add space
        '?': '? ',
        '!': '! ',
        '.': '. ',
        ',': ', ',
        ':': ': ',
        ';': '; ',
    }
    
    # Words to insert before actions for natural flow
    ACTION_PREFIXES = {
        'en': ' ',  # Just space before action
        'ru': ' ',  # Just space before action
    }
    
    @classmethod
    def sanitize(cls, text: str, language: str = 'en') -> str:
        """
        Sanitize text for TTS synthesis while preserving emotional punctuation.
        
        Args:
            text: Original text with emojis/special chars
            language: Target language (for language-specific handling)
            
        Returns:
            Clean text safe for TTS with emotional punctuation preserved
        """
        if not text:
            return ""
        
        original = text
        logger.debug(f"Sanitizing text: {text[:50]}...")
        
        # 1. Handle actions in asterisks FIRST
        text = cls._handle_actions(text, language)
        
        # 2. Handle ellipsis and punctuation for better pauses
        text = cls._handle_punctuation(text)
        
        # 3. Remove emojis (replace with space)
        text = cls.EMOJI_PATTERN.sub(' ', text)
        
        # 4. Replace special characters with words (but PRESERVE emotional punctuation)
        for char, replacement in cls.SPECIAL_CHARS.items():
            if char in text:
                text = text.replace(char, replacement)
        
        # 5. Remove markdown formatting BUT preserve emotional punctuation
        # Instead of stripping all punctuation, only strip specific markdown chars
        markdown_chars = '[]()~`#+\\|{}'  # Removed * _ ! ? . from being stripped
        text = re.sub(f'[{re.escape(markdown_chars)}]', '', text)
        
        # 6. Normalize unicode (convert accented chars to base form)
#        text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
        
        # 7. Clean up multiple spaces (but preserve intentional spacing)
        text = ' '.join(text.split())
        
        # 8. Ensure proper sentence ending if needed
        text = cls._ensure_sentence_end(text)
        
        logger.debug(f"Sanitized: {text[:50]}...")
        
        # Log if we changed anything
        if original != text:
            logger.info(f"Sanitized text for TTS: modified for TTS readability")
            if len(original) != len(text):
                logger.info(f"  Length change: {len(original)} → {len(text)} chars")
        
        return text
    
    @classmethod
    def _handle_actions(cls, text: str, language: str) -> str:
        """
        Convert actions in asterisks to narratable form.
        
        Example: 
            "*pours tea*" -> " (pours tea) "
        """
        def action_replacer(match):
            action = match.group(1).strip()
            
            # Add language-appropriate narration
            if language == 'ru':
                # For Russian, maybe add " * " or handle differently
                return f" {action} "
            else:
                # For English, wrap in parentheses for natural reading
                return f" ({action}) "
        
        return cls.ACTION_PATTERN.sub(action_replacer, text)
    
    @classmethod
    def _handle_punctuation(cls, text: str) -> str:
        """
        Handle punctuation to create natural pauses.
        Preserves exclamation marks, question marks, etc.
        """
        # First, protect ellipsis by replacing with a placeholder
        if '...' in text:
            text = text.replace('...', '…')  # Replace with single ellipsis character
        
        # Add spaces after punctuation if missing (but preserve the punctuation)
        for punct, replacement in cls.PAUSE_MARKERS.items():
            # Look for punctuation followed by a word without space
            pattern = re.escape(punct) + r'(?=[^\s])'
            text = re.sub(pattern, replacement, text)
        
        # Restore ellipsis with proper spacing
        text = text.replace('…', '... ')
        
        return text
    
    @classmethod
    def _ensure_sentence_end(cls, text: str) -> str:
        """Ensure text ends with proper punctuation, but don't add if not needed."""
        if text and text[-1] not in '.!?':
            # Only add period if it makes sense (text has content)
            if len(text) > 0 and not text[-1].isspace():
                return text + '.'
        return text
    
    @classmethod
    def sanitize_telegram_text(cls, text: str, language: str = 'en') -> str:
        """
        Specifically clean Telegram message text.
        Handles @mentions, #hashtags, etc. while preserving emotion.
        """
        # Handle @mentions
        text = re.sub(r'@(\w+)', r' at \1 ', text)
        
        # Handle #hashtags
        text = re.sub(r'#(\w+)', r' hashtag \1 ', text)
        
        # Handle URLs
        text = re.sub(r'https?://\S+', ' link ', text)
        
        return cls.sanitize(text, language)
    
    @classmethod
    def strip_emojis(cls, text: str) -> str:
        """Just remove emojis, keep everything else including punctuation."""
        return cls.EMOJI_PATTERN.sub('', text)
    
    @classmethod
    def debug_sanitize(cls, text: str, language: str = 'en'):
        """Show step-by-step sanitization for debugging."""
        print(f"\n📝 Original: {text}")
        steps = []
        
        # Step 1: Actions
        step1 = cls._handle_actions(text, language)
        steps.append(("Actions", step1))
        
        # Step 2: Punctuation spacing
        step2 = cls._handle_punctuation(step1)
        steps.append(("Punctuation spacing", step2))
        
        # Step 3: Emojis
        step3 = cls.EMOJI_PATTERN.sub(' ', step2)
        steps.append(("Emojis removed", step3))
        
        # Step 4: Special chars (preserving ! ? .)
        step4 = step3
        for char, replacement in cls.SPECIAL_CHARS.items():
            if char in step4:
                step4 = step4.replace(char, replacement)
        steps.append(("Special chars replaced", step4))
        
        # Step 5: Markdown removal (preserving punctuation)
        markdown_chars = '[]()~`#+\\|{}'
        step5 = re.sub(f'[{re.escape(markdown_chars)}]', '', step4)
        steps.append(("Markdown removed", step5))
        
        # Step 6: Normalize
        step6 = unicodedata.normalize('NFKD', step5).encode('ascii', 'ignore').decode('ascii')
        steps.append(("Normalized", step6))
        
        # Step 7: Clean spaces
        step7 = ' '.join(step6.split())
        steps.append(("Spaces cleaned", step7))
        
        # Step 8: Sentence end
        step8 = cls._ensure_sentence_end(step7)
        steps.append(("Sentence end", step8))
        
        for step_name, step_text in steps:
            print(f"  → {step_name}: {step_text[:50]}...")
        
        return step8

# Singleton instance
sanitizer = TextSanitizer()
