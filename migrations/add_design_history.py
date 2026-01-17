"""
Migration script to add design_history table
"""
import sqlite3
from pathlib import Path

DB_PATH = Path("ar-db.db")

def migrate():
    """Add design_history table"""
    if not DB_PATH.exists():
        print(f"Database not found at {DB_PATH}")
        return
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        # Create DesignHistory table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS design_history (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                design_name TEXT,
                prompt TEXT,
                selections TEXT,
                image_urls TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES user(id)
            )
        """)
        print("✅ Created design_history table")
        
        # Create indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_design_history_user_id ON design_history(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_design_history_created_at ON design_history(created_at DESC)")
        
        conn.commit()
        print("✅ Migration completed successfully!")
        
    except Exception as e:
        conn.rollback()
        print(f"\n❌ Migration failed: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
