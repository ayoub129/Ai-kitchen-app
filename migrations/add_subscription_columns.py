"""
Migration script to add subscription columns to User table
Run this once to update the database schema
"""
import sqlite3
import os
from pathlib import Path

DB_PATH = Path("ar-db.db")

def migrate():
    """Add subscription columns to User table"""
    if not DB_PATH.exists():
        print(f"Database not found at {DB_PATH}")
        return
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    try:
        # Check which columns already exist
        cursor.execute("PRAGMA table_info(user)")
        existing_columns = [row[1] for row in cursor.fetchall()]
        
        # Add columns if they don't exist
        columns_to_add = [
            ("subscription_plan", "TEXT DEFAULT 'free'"),
            ("subscription_status", "TEXT DEFAULT 'active'"),
            ("subscription_expires_at", "DATETIME"),
            ("subscription_canceled_at", "DATETIME"),
            ("paypal_subscription_id", "TEXT")
        ]
        
        for column_name, column_def in columns_to_add:
            if column_name not in existing_columns:
                try:
                    cursor.execute(f"ALTER TABLE user ADD COLUMN {column_name} {column_def}")
                    print(f"✅ Added column: {column_name}")
                except sqlite3.OperationalError as e:
                    print(f"⚠️  Could not add {column_name}: {e}")
            else:
                print(f"✓ Column {column_name} already exists")
        
        # Create Subscription table if it doesn't exist
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                plan_type TEXT NOT NULL,
                status TEXT DEFAULT 'active',
                amount REAL NOT NULL,
                billing_cycle TEXT DEFAULT 'monthly',
                current_period_start DATETIME NOT NULL,
                current_period_end DATETIME NOT NULL,
                cancel_at_period_end BOOLEAN DEFAULT 0,
                canceled_at DATETIME,
                paypal_subscription_id TEXT UNIQUE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES user(id)
            )
        """)
        print("✅ Created subscriptions table")
        
        # Create FreeTrialUsage table if it doesn't exist
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS free_trial_usage (
                id INTEGER PRIMARY KEY,
                ip_address TEXT UNIQUE NOT NULL,
                used_count INTEGER DEFAULT 0,
                first_used_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                last_used_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                blocked BOOLEAN DEFAULT 0,
                blocked_at DATETIME
            )
        """)
        print("✅ Created free_trial_usage table")
        
        # Create indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_subscriptions_user_id ON subscriptions(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_subscriptions_status ON subscriptions(status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_free_trial_ip ON free_trial_usage(ip_address)")
        
        conn.commit()
        print("\n✅ Migration completed successfully!")
        
    except Exception as e:
        conn.rollback()
        print(f"\n❌ Migration failed: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
