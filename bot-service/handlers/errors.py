import logging
from telegram import Update
from telegram.ext import ContextTypes

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log the error and send a user-friendly message."""
    # Log the error (always in English)
    logging.error(f"Update {update} caused error {context.error}", exc_info=context.error)
    
    # Only send a message if the error occurred in a user chat
    if update and update.effective_chat:
        # Get user's language for error message
        from services.i18n import i18n
        user_lang = i18n.get_user_language(update)
        error_text = i18n.get('errors.general', lang=user_lang)
        
        await update.effective_chat.send_message(error_text)