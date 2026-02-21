from telegram import Update
from telegram.ext import ContextTypes
from config import Config
from services.tts_client import tts_client
from services.database import get_db_connection

async def list_voices_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """List available voices."""
    voices = await tts_client.list_voices()
    
    if voices and voices.get('voices'):
        # Group voices by first letter for display
        voice_list = voices['voices']
        response = ["🎤 *Available Voices:*\n"]
        
        # Show first 20 voices (Telegram message limit)
        for i, voice in enumerate(voice_list[:20], 1):
            response.append(f"{i}. {voice}")
        
        if len(voice_list) > 20:
            response.append(f"\n... and {len(voice_list) - 20} more")
        
        await update.message.reply_text("\n".join(response), parse_mode='Markdown')
    else:
        await update.message.reply_text("❌ Could not fetch voice list.")

async def set_companion_voice_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Set voice for current companion (admin only)."""
    # This would be an admin command to update companion profiles
    if not context.args:
        await update.message.reply_text(
            "Usage: `/setvoice <companion_id> <voice_name>`\n"
            "Example: `/setvoice 7 'Damien Black'`",
            parse_mode='Markdown'
        )
        return
    
    # This would require admin authentication
    # For now, just show help
    await update.message.reply_text(
        "This command requires admin privileges.\n"
        "Use /listvoices to see available voices."
    )
    
async def voice_toggle_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Toggle voice responses on/off."""
    Config.VOICE_ENABLED = not Config.VOICE_ENABLED
    
    status = "enabled" if Config.VOICE_ENABLED else "disabled"
    await update.message.reply_text(
        f"🎤 Voice responses are now *{status}*.\n"
        f"Next messages will be sent as {'voice' if Config.VOICE_ENABLED else 'text'}.",
        parse_mode='Markdown'
    )

async def voice_test_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Test TTS with a sample message."""
    test_text = "Hello! This is a test of the voice synthesis system."
    
    await update.message.reply_text("Testing voice synthesis...")
    
    audio_path = await tts_client.synthesize(test_text, "en")
    
    if audio_path:
        with open(audio_path, 'rb') as audio_file:
            await update.message.reply_voice(
                voice=audio_file,
                caption="Test voice message"
            )
        os.unlink(audio_path)
    else:
        await update.message.reply_text("❌ TTS service unavailable.")

async def voice_lang_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Set preferred voice language."""
    if context.args:
        new_lang = context.args[0].lower()
        # Update user's preference in database
        from services.database import update_user_telegram_info
        await update_user_telegram_info(
            user_id=update.effective_user.id,
            telegram_language=new_lang
        )
        
        await update.message.reply_text(
            f"🗣️ Voice language set to *{new_lang}*.\n"
            f"Next voice messages will use this language.",
            parse_mode='Markdown'
        )
    else:
        await update.message.reply_text(
            "Usage: `/voicelang <language>`\n"
            "Example: `/voicelang ru` for Russian\n"
            "Supported: en, ru, es, fr, de, it, pt, pl, tr, ar, zh-cn, ja, ko, hi",
            parse_mode='Markdown'
        )
