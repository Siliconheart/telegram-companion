# handlers/commands.py
from telegram import Update
from telegram.ext import ContextTypes
from services.database import clear_user_history, set_user_language, get_user_language as get_db_lang
from services.i18n import i18n

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /start command."""
    user = update.effective_user
    
    # Get user's language from Telegram and store it
    user_lang = i18n.get_user_language(update, user.id)
    if not get_db_lang(user.id):
        set_user_language(user.id, user_lang)
        logger.info(f"Set initial language for user {user.id}: {user_lang}")
    
    # Get translated welcome message
    welcome_text = i18n.get(
        'commands.start.welcome',
        lang=user_lang,
        user_name=user.first_name
    )
    
    await update.message.reply_text(welcome_text)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /help command."""
    user = update.effective_user
    user_lang = i18n.get_user_language(update, user.id)
    
    help_text = i18n.get('commands.help.text', lang=user_lang)
    await update.message.reply_text(help_text, parse_mode='Markdown')

async def about_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /about command."""
    user = update.effective_user
    user_lang = i18n.get_user_language(update, user.id)
    
    about_text = i18n.get('commands.about.text', lang=user_lang)
    await update.message.reply_text(about_text, parse_mode='Markdown')

async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /clear command - clears conversation history."""
    user = update.effective_user
    user_lang = i18n.get_user_language(update, user.id)
    
    if clear_user_history(user.id):
        confirmation_text = i18n.get(
            'commands.clear.success',
            lang=user_lang,
            user_name=user.first_name
        )
        await update.message.reply_text(confirmation_text, parse_mode='Markdown')
    else:
        error_text = i18n.get('commands.clear.error', lang=user_lang)
        await update.message.reply_text(error_text)

async def language_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /language command - manually set language."""
    user = update.effective_user
    
    if not context.args:
        # Show current language and options
        current_lang = i18n.get_user_language(update, user.id)
        await update.message.reply_text(
            f"🌐 Your current language: {current_lang}\n"
            f"To change: /language ru or /language en"
        )
        return
    
    new_lang = context.args[0].lower()
    if new_lang in i18n.supported_languages:
        set_user_language(user.id, new_lang)
        await update.message.reply_text(
            i18n.get('commands.start.welcome', lang=new_lang, user_name=user.first_name)
        )
    else:
        await update.message.reply_text(
            f"❌ Unsupported language. Supported: {', '.join(i18n.supported_languages)}"
        )
