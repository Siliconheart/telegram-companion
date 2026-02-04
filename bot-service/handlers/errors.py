import logging
from telegram import Update
from telegram.ext import ContextTypes

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log the error and send a user-friendly message."""
    # Log the error
    logging.error(f"Update {update} caused error {context.error}", exc_info=context.error)
    
    # Only send a message if the error occurred in a user chat
    if update and update.effective_chat:
        await update.effective_chat.send_message(
            "Sorry, I encountered an error processing your command. Please try again."
        )
