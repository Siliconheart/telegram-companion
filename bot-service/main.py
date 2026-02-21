import logging

from telegram import Update
from telegram.ext import Application

from config import Config
from services.database import init_database
from handlers.commands import (
    start_command, help_command, about_command, clear_command, language_command
)
from handlers.messages import handle_message, handle_voice
from handlers.commands import language_command
from handlers.errors import error_handler
from telegram.ext import CommandHandler, MessageHandler, filters
from handlers.companions import (
    companions_command,
    set_companion_command,
    myprofile_command
)
from handlers.voice_commands import (
    voice_toggle_command,
    voice_test_command,
    voice_lang_command,
    list_voices_command,
    set_companion_voice_command
)

def main():
    """Main function to set up and run the bot."""
    # Set up logging
    logging.basicConfig(
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        level=logging.DEBUG
    )
    
    # Initialize the PostgreSQL database
    init_database()
    
    # Create the Application
    application = Application.builder().token(Config.BOT_TOKEN).build()

    # Register the error handler
    application.add_error_handler(error_handler)

    # Register command handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("about", about_command))
    application.add_handler(CommandHandler("clear", clear_command))
    application.add_handler(CommandHandler("language", language_command))

    # Register companion command handlers
    application.add_handler(CommandHandler("companions", companions_command))
    application.add_handler(CommandHandler("setcompanion", set_companion_command))
    application.add_handler(CommandHandler("myprofile", myprofile_command))

    # Voice command handlers:
    application.add_handler(CommandHandler("voicetoggle", voice_toggle_command))
    application.add_handler(CommandHandler("voicetest", voice_test_command))
    application.add_handler(CommandHandler("voicelang", voice_lang_command))
    application.add_handler(CommandHandler("listvoices", list_voices_command))
    application.add_handler(CommandHandler("setvoice", set_companion_voice_command))
    
    # Register language command
    application.add_handler(CommandHandler("language", language_command))

    # Message handler (for non-command text)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(MessageHandler(filters.VOICE, handle_voice))
    
    # Start the Bot
    logging.info("Starting bot...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
