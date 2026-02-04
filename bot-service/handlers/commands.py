from telegram import Update
from telegram.ext import ContextTypes
from services.database import clear_user_history

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /start command."""
    user = update.effective_user
    welcome_text = (
        f"[BOT] Hello {user.first_name}! 👋\n\n"
        "I'm your local AI companion, powered by open-source models running right here.\n"
        "Just send me a message and I'll respond!\n\n"
        "My memory is enabled, so I can remember our conversation.\n"
        "Use /help to see all available commands."
    )
    await update.message.reply_text(welcome_text)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /help command."""
    help_text = (
        "🤖 *Available Commands:*\n\n"
        "*/start* - Welcome message and introduction\n"
        "*/help* - Show this help message\n"
        "*/clear* - Clear our conversation history and start fresh\n"
        "*/about* - Information about this bot\n\n"
        "Just send me a regular message to chat!"
    )
    await update.message.reply_text(help_text, parse_mode='Markdown')

async def about_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /about command."""
    about_text = (
        "🧠 *AI Companion Bot*\n\n"
        "• *Version:* 0.1.3 (Local Edition)\n"
        "• *Architecture:* Runs entirely on local hardware\n"
        "• *Model:* Custom GGUF via Ollama\n"
        "• *Memory:* PostgreSQL database\n"
        "• *Source:* Private/local deployment\n\n"
        "This bot processes all conversations locally without any cloud connections."
        "This bot can store your inputs in database - think before posting senstive information."
    )
    await update.message.reply_text(about_text, parse_mode='Markdown')

async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /clear command - clears conversation history."""
    user = update.effective_user
    
    if clear_user_history(user.id):
        confirmation_text = (
            f"🧹 *Conversation cleared!* \n\n"
            f"Hi {user.first_name}, I've forgotten our previous chat.\n"
            f"Ready for a fresh conversation! What would you like to talk about?"
        )
        await update.message.reply_text(confirmation_text, parse_mode='Markdown')
    else:
        error_text = "Sorry, I encountered an error while clearing the history. Please try again."
        await update.message.reply_text(error_text)
