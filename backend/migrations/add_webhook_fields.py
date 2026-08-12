"""
Migration script to add webhook fields to stylists table.
Run this to update the database schema for calendar webhook support.
"""
from app.core.database import engine
from sqlalchemy import text

def migrate():
    """Add webhook-related columns to stylists table."""
    
    with engine.connect() as conn:
        # Check if columns already exist
        result = conn.execute(text("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'stylists' 
            AND column_name IN ('webhook_channel_id', 'webhook_channel_expiration', 'calendar_sync_token')
        """))
        existing_columns = [row[0] for row in result]
        
        # Add missing columns
        if 'webhook_channel_id' not in existing_columns:
            conn.execute(text("""
                ALTER TABLE stylists 
                ADD COLUMN webhook_channel_id VARCHAR(255)
            """))
            print("Added webhook_channel_id column")
        
        if 'webhook_channel_expiration' not in existing_columns:
            conn.execute(text("""
                ALTER TABLE stylists 
                ADD COLUMN webhook_channel_expiration TIMESTAMP WITH TIME ZONE
            """))
            print("Added webhook_channel_expiration column")
        
        if 'calendar_sync_token' not in existing_columns:
            conn.execute(text("""
                ALTER TABLE stylists 
                ADD COLUMN calendar_sync_token TEXT
            """))
            print("Added calendar_sync_token column")
        
        conn.commit()
        print("Migration completed successfully")

if __name__ == "__main__":
    migrate()