from app.core.database import engine
from sqlalchemy import text

with engine.connect() as conn:
    # Check if conflict_reason column exists
    result = conn.execute(text("""
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_name = 'appointments' 
        AND column_name = 'conflict_reason'
    """))
    exists = result.fetchone()
    if not exists:
        conn.execute(text("ALTER TABLE appointments ADD COLUMN conflict_reason VARCHAR(255)"))
        conn.commit()
        print('Added conflict_reason column')
    else:
        print('conflict_reason column already exists')
