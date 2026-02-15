import logging
import asyncio
import os
from services.tts_client import tts_client
from telegram import Update
from telegram.ext import ContextTypes

from services.database import get_user_history, save_user_history
from services.ollama_client import ollama_client
from utils.message_splitter import split_long_message
from services.i18n import i18n  # Import i18n

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for all text messages from users."""
    user = update.effective_user
    user_message = update.message.text

    logging.info(f"Received message from user {user.id}: {user_message}")

    # 1. Update user's Telegram info
    from services.database import update_user_telegram_info, get_user_language as get_db_lang
    await update_user_telegram_info(
        bot=context.bot,
        user_id=user.id,
        user=user
    )
    
    # 2. Get user's language preference (DB first, then Telegram)
    user_lang = i18n.get_user_language(update, user.id)
    
    # 2.1. Get user profile with companion info and history
    from services.database import get_or_create_user_profile
    user_profile = get_or_create_user_profile(user.id)
    history = user_profile.get('history', [])

    # 3. Get companion language from database
    companion_language = user_profile.get('language', 'en')
    
    # 4. Build personalized system prompt using i18n
    system_prompt = build_companion_prompt(user_profile, companion_language)

    # 5. Send typing indicator
    await update.message.chat.send_action(action="typing")

    # 6. Get AI response with companion personality
    from services.ollama_client import ollama_client
    ai_response = ollama_client.get_response(
        user_message=user_message,
        user_history=history,
        system_prompt=system_prompt
    )

    # 7. Save to history (filtering bot messages)
    if not ai_response.startswith("[BOT]"):
        history.append({"user": user_message, "assistant": ai_response})
        logging.info(f"Saved response from companion: {user_profile.get('companion_name', 'Unknown')}")
    else:
        history.append({"user": user_message, "assistant": ""})
        logging.info(f"Bot generated fallback: {ai_response[:50]}...")

    # 8. Limit history and save
    if len(history) > 20:
        history = history[-20:]

    from services.database import save_user_history
    save_user_history(user.id, history)

    # 9. Send response - WITH VOICE if enabled and successful
    if tts_client.enabled and not ai_response.startswith("[BOT]"):
        tts_language = companion_language if companion_language in ['en', 'ru'] else 'en'
        await _send_voice_response(update, ai_response, tts_language)
    else:
        await _send_text_response(update, ai_response, companion_language)  # Pass language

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
    if user_profile.get('telegram_username'):
        user_info_parts.append(f"Username: @{user_profile['telegram_username']}")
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

async def _send_voice_response(update: Update, text: str, language: str):
    """Send response as voice message."""
    try:
        # Generate speech
        audio_path = await tts_client.synthesize(text, language)

        if audio_path and os.path.exists(audio_path):
            # Send voice message
            with open(audio_path, 'rb') as audio_file:
                await update.message.reply_voice(
                    voice=audio_file,
                    caption="🎤 " + text[:100] + ("..." if len(text) > 100 else "")
                )

            # Clean up temporary file
            os.unlink(audio_path)
            logging.info("Voice message sent successfully")
        else:
            # Fallback to text
            logging.warning("TTS failed, falling back to text")
            await _send_text_response(update, text, language)

    except Exception as e:
        logging.error(f"Error sending voice: {e}")
        await _send_text_response(update, text, language)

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
