import logging
import asyncio
import os
import tempfile
from services.tts_client import tts_client
from services.stt_client import stt_client  # NEW
from telegram import Update
from telegram.ext import ContextTypes

from services.database import get_user_history, save_user_history, get_or_create_user_profile
from services.ollama_client import ollama_client
from utils.message_splitter import split_long_message
from services.i18n import i18n
from utils.text_sanitizer import sanitizer

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for text messages."""
    user = update.effective_user
    user_message = update.message.text
    
    logging.info(f"📝 Text message from user {user.id}: {user_message[:50]}...")
    
    # Process text message
    await process_user_input(update, context, user_message)

async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for voice messages."""
    user = update.effective_user
    voice = update.message.voice
    
    logging.info(f"🎤 Voice message from user {user.id}, duration: {voice.duration}s")
    
    # Send processing message
    user_lang = i18n.get_user_language(update, user.id)
    processing_msg = await update.message.reply_text(
        i18n.get('voice.processing', lang=user_lang)
    )
    
    try:
        # Download voice file
        voice_file = await context.bot.get_file(voice.file_id)
        
        # Save to temporary file
        with tempfile.NamedTemporaryFile(suffix='.ogg', delete=False) as tmp:
            await voice_file.download_to_drive(tmp.name)
            audio_path = tmp.name
        
        logging.info(f"Downloaded voice to: {audio_path}")
        
        # Get user's language for STT hint
        user_profile = get_or_create_user_profile(user.id)
        stt_language = user_profile.get('language', 'en')
        if stt_language == 'ru':
            stt_language = 'ru'  # Hint for Russian
        
        # Transcribe audio
        result = await stt_client.transcribe(audio_path, language=stt_language)
        
        # Cleanup audio file
        os.unlink(audio_path)
        
        if result.get('success'):
            transcribed_text = result.get('text', '').strip()
            
            if transcribed_text:
                logging.info(f"✅ Transcribed: {transcribed_text[:100]}...")
                
                # Show transcription to user
                await processing_msg.edit_text(
                    f"🗣️ *You said:* {transcribed_text}\n\n_Processing..._",
                    parse_mode='Markdown'
                )
                
                # Process the transcribed text
                await process_user_input(update, context, transcribed_text, 
                                       processing_msg=processing_msg)
            else:
                await processing_msg.edit_text(
                    i18n.get('voice.no_speech', lang=user_lang)
                )
        else:
            error_msg = result.get('error', 'Unknown error')
            logging.error(f"❌ Transcription failed: {error_msg}")
            await processing_msg.edit_text(
                i18n.get('voice.failed', lang=user_lang)
            )
            
    except Exception as e:
        logging.error(f"❌ Voice processing error: {e}", exc_info=True)
        await processing_msg.edit_text(
            i18n.get('errors.general', lang=user_lang)
        )

async def process_user_input(update: Update, context: ContextTypes.DEFAULT_TYPE, 
                            user_message: str, processing_msg=None):
    """Process user input (text or transcribed voice)."""
    user = update.effective_user
    
    # 1. Update user's Telegram info
    from services.database import update_user_telegram_info
    await update_user_telegram_info(
        bot=context.bot,
        user_id=user.id,
        user=user
    )
    
    # 2. Get user profile and history
    from services.database import get_or_create_user_profile
    user_profile = get_or_create_user_profile(user.id)
    history = user_profile.get('history', [])
    
    # 3. Get user's language preference
    user_lang = i18n.get_user_language(update, user.id)
    
    # 4. Get companion language
    companion_language = user_profile.get('language', 'en')
    
    # 5. Build system prompt
    system_prompt = build_companion_prompt(user_profile, companion_language)
    
    # 6. Send typing indicator
    await update.message.chat.send_action(action="typing")
    
    # 7. Get AI response
    ai_response = ollama_client.get_response(
        user_message=user_message,
        user_history=history,
        system_prompt=system_prompt
    )
    
    # 8. Save to history
    if not ai_response.startswith("[BOT]"):
        history.append({"user": user_message, "assistant": ai_response})
        logging.info(f"Saved response to history")
    else:
        history.append({"user": user_message, "assistant": ""})
        logging.info(f"Bot generated fallback: {ai_response[:50]}...")
    
    # 9. Limit history and save
    if len(history) > 20:
        history = history[-20:]
    
    from services.database import save_user_history
    save_user_history(user.id, history)
    
    # 10. Send response
    if processing_msg:
        await processing_msg.delete()
    
    if tts_client.enabled and not ai_response.startswith("[BOT]"):
        tts_language = companion_language if companion_language in ['en', 'ru'] else 'en'
        await _send_voice_response(update, ai_response, user_profile)
    else:
        await _send_text_response(update, ai_response, user_lang)

def build_companion_prompt(user_profile: dict, language: str = 'en') -> str:
    """Build system prompt from companion profile using i18n."""

    # Format arrays into strings
    characteristics = ', '.join(user_profile.get('characteristics', []) or [])
    communication_style = ', '.join(user_profile.get('communication_style', []) or [])
    forbidden_phrases = ', '.join(user_profile.get('forbidden_phrases', []) or [])

    # Build user info string (keep in English for consistency)
    user_info_parts = []
    if user_profile.get('telegram_first_name'):
        user_info_parts.append(f"Name: {user_profile['telegram_first_name']}")
    elif user_profile.get('telegram_username'):
        user_info_parts.append(f"Name: {user_profile['telegram_username']}")
    if user_profile.get('telegram_bio'):
        user_info_parts.append(f"Bio: {user_profile['telegram_bio'][:100]}...")

    user_info = '; '.join(user_info_parts) if user_info_parts else "A friendly user"

    # Get prompt from i18n service
    return i18n.get_system_prompt(
        language=language,
        companion_name=user_profile.get('companion_name', 'Nova'),
        characteristics=characteristics,
        communication_style=communication_style,
        forbidden_phrases=forbidden_phrases,
        user_info=user_info
    )

async def _send_voice_response(update: Update, text: str, user_profile: dict):
    """Send response as voice message using companion's voice."""
    try:
        # Get companion voice settings from profile
        companion_voice = user_profile.get('voice', 'Ana Florence')
        companion_language = user_profile.get('voice_language', user_profile.get('language', 'en'))
        companion_name = user_profile.get('companion_name', 'Nova')
        
        # Sanitize text
        sanitized_text = sanitizer.sanitize_telegram_text(text, companion_language)
        
        if sanitized_text != text:
            logging.info(f"Sanitized text for TTS with voice {companion_voice}")
        
        # Generate speech with companion's voice
        audio_path = await tts_client.synthesize(
            text=sanitized_text, 
            voice=companion_voice,
            language=companion_language
        )

        if audio_path and os.path.exists(audio_path):
            # Send voice message with caption showing which voice
            with open(audio_path, 'rb') as audio_file:
                await update.message.reply_voice(
                    voice=audio_file,
                    caption=f"🎤 {companion_name}: " + text[:100] + ("..." if len(text) > 100 else "")
                )

            # Clean up
            os.unlink(audio_path)
            logging.info(f"Voice message sent with voice: {companion_voice}")
        else:
            logging.warning(f"TTS failed for voice {companion_voice}, falling back to text")
            await _send_text_response(update, text, companion_language)

    except Exception as e:
        logging.error(f"Error sending voice with {companion_voice}: {e}")
        await _send_text_response(update, text, companion_language)

async def _send_text_response(update: Update, text: str, language: str = 'en'):
    """Send response as text (with splitting if needed), using i18n for messages."""
    from utils.message_splitter import split_long_message

    message_chunks = split_long_message(text)

    if len(message_chunks) > 1:
        # Use translated continuation message
        first_message = f"{message_chunks[0]}\n\n[{i18n.get('messages.continues', lang=language)}]"
        await update.message.reply_text(first_message)

        for i, chunk in enumerate(message_chunks[1:], 2):
            await asyncio.sleep(0.5)
            # Add part number in user's language
            part_text = i18n.get('messages.part', lang=language, current=i, total=len(message_chunks))
            chunk_msg = f"[{part_text}]\n{chunk}"
            await update.message.reply_text(chunk_msg)
    else:
        await update.message.reply_text(text)
