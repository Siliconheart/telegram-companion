# test_migrations.py
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from services.database import get_db_connection, init_database

def test_migrations():
    print("Testing database migrations...")
    
    # Initialize database (will run migrations)
    init_database()
    
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            # Check tables exist
            cur.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
                ORDER BY table_name;
            """)
            tables = [row['table_name'] for row in cur.fetchall()]
            print(f"✅ Tables in database: {tables}")
            
            # Check companion_profiles has data
            cur.execute("SELECT COUNT(*) as count FROM companion_profiles;")
            count = cur.fetchone()['count']
            print(f"✅ Companion profiles: {count}")
            
            # Check migrations table
            cur.execute("SELECT migration_name FROM _migrations ORDER BY applied_at;")
            migrations = cur.fetchall()
            print(f"✅ Applied migrations: {len(migrations)}")
            for mig in migrations:
                print(f"   - {mig['migration_name']}")
                
    finally:
        conn.close()

if __name__ == "__main__":
    test_migrations()
