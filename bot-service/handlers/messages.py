import logging
import asyncio
import os
from services.tts_client import tts_client
from telegram import Update
from telegram.ext import ContextTypes

from services.database import get_user_history, save_user_history
from services.ollama_client import ollama_client
from utils.message_splitter import split_long_message

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for all text messages from users."""
    user = update.effective_user
    user_message = update.message.text
    
    logging.info(f"Received message from user {user.id}: {user_message}")
    
    # 1. Update user's Telegram info
    from services.database import update_user_telegram_info
    update_user_telegram_info(
        bot=context.bot,
        user_id=user.id,
        user=user
#        telegram_language=user.language_code,
#        telegram_username=user.username,
#        telegram_first_name=user.first_name,
#        telegram_last_name=user.last_name,
#        telegram_bio=getattr(user, 'bio', None)  # bio might not be available
    )
    
    # 2. Get user profile with companion info and history
    from services.database import get_or_create_user_profile
    user_profile = get_or_create_user_profile(user.id)
    history = user_profile.get('history', [])

    # 3. Get user's preferred language for TTS
    user_language = user_profile.get('telegram_language', 'en')
    
    # 4. Build personalized system prompt from companion info
    system_prompt = build_companion_prompt(user_profile)
    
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
        await _send_voice_response(update, ai_response, user_language)
    else:
        await _send_text_response(update, ai_response)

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
            await _send_text_response(update, text)
            
    except Exception as e:
        logging.error(f"Error sending voice: {e}")
        await _send_text_response(update, text)

async def _send_text_response(update: Update, text: str):
    """Send response as text (with splitting if needed)."""
    from utils.message_splitter import split_long_message
    
    message_chunks = split_long_message(text)
    
    if len(message_chunks) > 1:
        first_message = f"{message_chunks[0]}\n\n[Message continues...]"
        await update.message.reply_text(first_message)
        
        for i, chunk in enumerate(message_chunks[1:], 2):
            await asyncio.sleep(0.5)
            chunk_msg = f"[Part {i}/{len(message_chunks)}]\n{chunk}"
            await update.message.reply_text(chunk_msg)
    else:
        await update.message.reply_text(text)

def build_companion_prompt(user_profile: dict) -> str:
    """Build system prompt from companion profile."""
    companion_name = user_profile.get('companion_name', 'Nova')
    characteristics = ', '.join(user_profile.get('characteristics', []) or [])
    communication_style = ', '.join(user_profile.get('communication_style', []) or [])
    forbidden_phrases = ', '.join(user_profile.get('forbidden_phrases', []) or [])
    
    # Build user info string
    user_info_parts = []
    if user_profile.get('telegram_first_name'):
        user_info_parts.append(f"Name: {user_profile['telegram_first_name']}")
    if user_profile.get('telegram_username'):
        user_info_parts.append(f"Username: @{user_profile['telegram_username']}")
    if user_profile.get('telegram_bio'):
        user_info_parts.append(f"Bio: {user_profile['telegram_bio'][:100]}...")
    
    user_info = '; '.join(user_info_parts) if user_info_parts else "A friendly user"
    
    return f"""You are {companion_name}.

About your personality: {characteristics}

Your communication style: {communication_style}

Important rules: Never use these phrases: {forbidden_phrases}

You're talking to: {user_info}

Respond naturally as {companion_name}, staying true to your personality:"""

async def _send_response(update: Update, response_text: str):
    """Send response to user, splitting if too long."""
    message_chunks = split_long_message(response_text)
    
    if len(message_chunks) > 1:
        # Send first message with continuation note
        first_message = f"{message_chunks[0]}\n\n[Message continues...]"
        await update.message.reply_text(first_message)
        
        # Send remaining chunks
        for i, chunk in enumerate(message_chunks[1:], 2):
            await asyncio.sleep(0.5)
            chunk_msg = f"[Part {i}/{len(message_chunks)}]\n{chunk}"
            await update.message.reply_text(chunk_msg)
    else:
        # Single message
        await update.message.reply_text(response_text)
