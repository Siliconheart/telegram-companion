# services/migration_manager.py
import os
import logging
from services.database import get_db_connection

class MigrationManager:
    def __init__(self):
        self.migration_dir = os.path.join(os.path.dirname(__file__), '..', 'migrations')
    
    def list_migrations(self):
        """List all migration files and their status."""
        if not os.path.exists(self.migration_dir):
            return []
        
        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT migration_name FROM _migrations;")
                applied = [row['migration_name'] for row in cur.fetchall()]
                
                migrations = []
                for f in sorted(os.listdir(self.migration_dir)):
                    if f.endswith('.sql'):
                        migrations.append({
                            'file': f,
                            'applied': f in applied,
                            'path': os.path.join(self.migration_dir, f)
                        })
                return migrations
        finally:
            conn.close()
    
    def create_migration(self, name, description=""):
        """Create a new migration template."""
        filename = f"{len(self.list_migrations())+1:03d}_{name}.sql"
        filepath = os.path.join(self.migration_dir, filename)
        
        template = f"""-- Migration: {name}
-- Description: {description}
-- Created: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

BEGIN;

-- Your SQL statements here
-- Example: ALTER TABLE user_context ADD COLUMN new_column VARCHAR(255);

COMMIT;
"""
        with open(filepath, 'w') as f:
            f.write(template)
        
        logging.info(f"Created migration template: {filename}")
        return filepath

# Singleton instance
migration_manager = MigrationManager()
