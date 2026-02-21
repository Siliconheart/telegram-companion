import os
import logging
import json
import time
import psycopg2
from psycopg2.extras import RealDictCursor
from config import Config
from telegram import User

def get_db_connection():
    """Establish and return a connection to the PostgreSQL database."""
    return psycopg2.connect(Config.DATABASE_URL, cursor_factory=RealDictCursor)

def init_database(max_retries=5, delay=3):
    """Initialize database and run migrations."""
    conn = None
    for attempt in range(max_retries):
        try:
            conn = get_db_connection()
            with conn.cursor() as cur:
                # Create migrations table if not exists
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS _migrations (
                        id SERIAL PRIMARY KEY,
                        migration_name VARCHAR(255) NOT NULL UNIQUE,
                        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                # Get already applied migrations
                cur.execute("SELECT migration_name FROM _migrations ORDER BY id;")
                applied = [row['migration_name'] for row in cur.fetchall()]
                
                # Find and apply new migrations
                migration_dir = os.path.join(os.path.dirname(__file__), '..', 'migrations')
                if os.path.exists(migration_dir):
                    migration_files = sorted([f for f in os.listdir(migration_dir) 
                                            if f.endswith('.sql')])
                    
                    for migration_file in migration_files:
                        if migration_file not in applied:
                            logging.info(f"Applying migration: {migration_file}")
                            with open(os.path.join(migration_dir, migration_file), 'r') as f:
                                migration_sql = f.read()
                                cur.execute(migration_sql)
                            
                            # Record migration
                            cur.execute(
                                "INSERT INTO _migrations (migration_name) VALUES (%s);",
                                (migration_file,)
                            )
                
                conn.commit()
                logging.info("Database initialization and migrations completed.")
                return
                
        except Exception as e:
            logging.warning(f"Database initialization attempt {attempt + 1}/{max_retries} failed: {e}")
            if conn:
                conn.close()
            if attempt < max_retries - 1:
                time.sleep(delay)
            else:
                logging.error(f"Could not initialize database after {max_retries} attempts.")
                raise

def get_user_history(user_id: int) -> list:
    """Retrieve the conversation history for a specific user."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT history FROM user_context WHERE user_id = %s;", (user_id,))
            result = cur.fetchone()
            return result['history'] if result else []
    finally:
        conn.close()

def save_user_history(user_id: int, history: list):
    """Save or update the conversation history for a specific user."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO user_context (user_id, history)
                VALUES (%s, %s)
                ON CONFLICT (user_id) DO UPDATE
                SET history = EXCLUDED.history, updated_at = CURRENT_TIMESTAMP;
            """, (user_id, json.dumps(history)))
            conn.commit()
    finally:
        conn.close()

def clear_user_history(user_id: int) -> bool:
    """Clear the conversation history for a specific user."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO user_context (user_id, history)
                VALUES (%s, '[]'::jsonb)
                ON CONFLICT (user_id) DO UPDATE
                SET history = EXCLUDED.history, updated_at = CURRENT_TIMESTAMP;
            """, (user_id,))
            conn.commit()
        logging.info(f"Cleared history for user {user_id}")
        return True
    except Exception as e:
        logging.error(f"Error clearing history for user {user_id}: {e}")
        return False
    finally:
        conn.close()

def get_or_create_user_profile(user_id: int, user_data: dict = None) -> dict:
    """Get or create user profile with companion info."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            # Try to get existing profile with companion info
            cur.execute("""
                SELECT uc.*, cp.* 
                FROM user_context uc
                LEFT JOIN companion_profiles cp ON uc.selected_companion_id = cp.id
                WHERE uc.user_id = %s;
            """, (user_id,))
            result = cur.fetchone()
            
            if result:
                return result
            
            # Create new user profile
            default_companion_id = 1  # First companion
            
            cur.execute("""
                INSERT INTO user_context (
                    user_id, history, telegram_language, telegram_username,
                    telegram_first_name, telegram_last_name, telegram_bio,
                    selected_companion_id, custom_companion_preferences
                ) VALUES (%s, '[]'::jsonb, %s, %s, %s, %s, %s, %s, '{}'::jsonb)
                RETURNING *;
            """, (
                user_id,
                user_data.get('language_code') if user_data else None,
                user_data.get('username') if user_data else None,
                user_data.get('first_name') if user_data else None,
                user_data.get('last_name') if user_data else None,
                user_data.get('bio') if user_data else None,
                default_companion_id
            ))
            
            conn.commit()
            new_user = cur.fetchone()
            
            # Get companion info for the new user
            cur.execute("""
                SELECT cp.* FROM companion_profiles cp 
                WHERE cp.id = %s;
            """, (default_companion_id,))
            companion_info = cur.fetchone()
            
            return {**new_user, **companion_info} if companion_info else new_user
            
    finally:
        conn.close()

# services/database.py - Update update_user_telegram_info
async def update_user_telegram_info(bot, user_id: int, user: User = None, **kwargs):
    """Update user's Telegram info WITHOUT overwriting language preference."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            # First, get current user preferences
            cur.execute("""
                SELECT telegram_language FROM user_context WHERE user_id = %s;
            """, (user_id,))
            current = cur.fetchone()
            current_lang = current['telegram_language'] if current else None
            
            # Prepare updates - DON'T override existing language preference
            updates = {}
            
            # Only set language if it's not already set
            if user and user.language_code and not current_lang:
                updates['telegram_language'] = user.language_code
                logging.info(f"Setting initial language for user {user_id}: {user.language_code}")
            
            # Always update other user info
            if user and user.username:
                updates['telegram_username'] = user.username
            if user and user.first_name:
                updates['telegram_first_name'] = user.first_name
            if user and user.last_name:
                updates['telegram_last_name'] = user.last_name
            
            # Try to get bio
            if bot and user_id:
                try:
                    chat = await bot.get_chat(user_id)
                    if hasattr(chat, 'bio') and chat.bio:
                        updates['telegram_bio'] = chat.bio
                except Exception as e:
                    logging.debug(f"Could not fetch bio: {e}")
            
            # Add any explicit kwargs
            for k, v in kwargs.items():
                if v is not None:
                    updates[k] = v
            
            if not updates:
                logging.debug(f"No updates for user {user_id}")
                return
            
            # Build and execute update query
            set_clause = ', '.join([f"{k} = %s" for k in updates.keys()])
            values = list(updates.values()) + [user_id]
            
            cur.execute(f"""
                UPDATE user_context 
                SET {set_clause}, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = %s;
            """, values)
            conn.commit()
            
            logging.info(f"Updated user info for {user_id}. Fields: {list(updates.keys())}")
            
    except Exception as e:
        logging.error(f"Error updating user info for {user_id}: {e}", exc_info=True)
    finally:
        conn.close()

def get_companion_profile(companion_id: int) -> dict:
    """Get companion profile by ID including voice settings."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, profile_name, language, companion_name, 
                       characteristics, communication_style, forbidden_phrases,
                       voice, voice_language
                FROM companion_profiles
                WHERE id = %s;
            """, (companion_id,))
            return cur.fetchone()
    finally:
        conn.close()

def get_available_companions(language: str = None) -> list:
    """Get list of available companions, optionally filtered by language."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            if language:
                cur.execute("""
                    SELECT * FROM companion_profiles 
                    WHERE language = %s 
                    ORDER BY id;
                """, (language,))
            else:
                cur.execute("SELECT * FROM companion_profiles ORDER BY language, id;")
            return cur.fetchall()
    finally:
        conn.close()

# functions to get/set user language
def get_user_language(user_id: int) -> str:
    """Get user's preferred language from database."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT telegram_language FROM user_context WHERE user_id = %s;", (user_id,))
            result = cur.fetchone()
            return result['telegram_language'] if result and result['telegram_language'] else None
    finally:
        conn.close()

def set_user_language(user_id: int, language: str):
    """Set user's preferred language in database."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO user_context (user_id, telegram_language)
                VALUES (%s, %s)
                ON CONFLICT (user_id) DO UPDATE
                SET telegram_language = EXCLUDED.telegram_language, updated_at = CURRENT_TIMESTAMP;
            """, (user_id, language))
            conn.commit()
    finally:
        conn.close()

def get_user_companion(user_id: int) -> dict:
    """Get user's currently selected companion with voice info."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT cp.* 
                FROM user_context uc
                JOIN companion_profiles cp ON uc.selected_companion_id = cp.id
                WHERE uc.user_id = %s;
            """, (user_id,))
            return cur.fetchone()
    finally:
        conn.close()
