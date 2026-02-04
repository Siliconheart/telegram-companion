# handlers/companions.py
import logging
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
from telegram.helpers import escape_markdown
from services.database import (
    get_available_companions, 
    get_companion_profile,
    update_user_telegram_info
)

async def companions_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show available companions."""
    user_lang = update.effective_user.language_code or 'en'
    companions = get_available_companions(language=user_lang)
    
    if not companions:
        await update.message.reply_text(
            "No companions available for your language yet. "
            "Showing all companions instead."
        )
        companions = get_available_companions()
    
    response = ["🌟 Available Companions:\n"]
    for comp in companions:
        response.append(
            f"{comp['id']}. *{comp['companion_name']}* ({comp['language']})\n"
            f"   {comp['characteristics'][0] if comp['characteristics'] else 'Friendly companion'}\n"
            f"   Use `/setcompanion {comp['id']}` to choose\n"
        )
    
    await update.message.reply_text("\n".join(response), parse_mode='Markdown')

async def set_companion_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Change user's companion."""
    user_id = update.effective_user.id
    
    if not context.args:
        await update.message.reply_text(
            "Usage: `/setcompanion <companion_id>`\n"
            "Use `/companions` to see available options.",
            parse_mode='Markdown'
        )
        return
    
    try:
        companion_id = int(context.args[0])
        companion = get_companion_profile(companion_id)
        
        if not companion:
            await update.message.reply_text(f"❌ Companion ID {companion_id} not found.")
            return
        
        # Update user's companion
        from services.database import get_db_connection
        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE user_context 
                    SET selected_companion_id = %s, updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = %s;
                """, (companion_id, user_id))
                conn.commit()
                
                await update.message.reply_text(
                    f"✅ Your companion is now *{companion['companion_name']}*!\n\n"
                    f"_{companion['characteristics'][0] if companion['characteristics'] else 'A new friend awaits'}_\n\n"
                    f"Say hello to start your conversation!",
                    parse_mode='Markdown'
                )
                logging.info(f"User {user_id} switched to companion: {companion['companion_name']}")
        finally:
            conn.close()
            
    except ValueError:
        await update.message.reply_text("❌ Please provide a valid companion ID (number).")

async def myprofile_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show user's profile and current companion."""
    user = update.effective_user

    # Fetch and update bio before showing profile
    from services.database import update_user_telegram_info
    await update_user_telegram_info(
        bot=context.bot,
        user_id=user.id,
        user=user
    )

    from services.database import get_or_create_user_profile
    
    profile = get_or_create_user_profile(user.id)

    # Helper function to safely format values
    def safe_get(key, default="Not set"):
        value = profile.get(key)
        return value if value is not None else default
    
    def format_bio(bio_text):
        if not bio_text:
            return "Not set"
        if len(bio_text) > 50:
            return f"{bio_text[:50]}..."
        return bio_text
    
    # Safely get companion characteristics
    companion_chars = profile.get('characteristics')
    first_characteristic = companion_chars[0] if companion_chars and len(companion_chars) > 0 else 'Friendly'
    
    response = [
        f"👤 *{user.first_name}'s Profile*",
        "",
        "📱 *Telegram Info:*",
        f"• Name: {escape_markdown(profile.get('telegram_first_name', 'Not set'))} {profile.get('telegram_last_name', '')}",
        f"• Username: @{escape_markdown(profile.get('telegram_username', 'Not set'))}",
        f"• Language: {profile.get('telegram_language', 'Auto')}",
        f"• Bio: {escape_markdown(format_bio(profile.get('telegram_bio')))}",
        "",
        "🎭 *Current Companion:*",
        f"• Name: {escape_markdown(profile.get('companion_name', 'Nova'))}",
        f"• Style: {escape_markdown(first_characteristic)}",
        f"• Language: {profile.get('language', 'en')}",
        "",
        "🔧 *Commands:*",
        "• `/companions` - Browse available companions",
        "• `/setcompanion <id>` - Switch companion",
        "• `/clear` - Reset conversation history",
    ]
    
    await update.message.reply_text("\n".join(response), parse_mode='Markdown')
