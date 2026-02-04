import logging
import asyncio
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
    
    # 2. Get user profile with companion info
    from services.database import get_or_create_user_profile
    user_profile = get_or_create_user_profile(user.id)
    
    # 3. Get conversation history
    history = user_profile.get('history', [])
    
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
    
    # 9. Send response
    await _send_response(update, ai_response)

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
