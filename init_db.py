import sqlite3

def setup_database():
    conn = sqlite3.connect('jobs.db')
    cursor = conn.cursor()
    print("Refreshing job_matches table...")
    cursor.execute("DROP TABLE IF EXISTS job_matches") # This is required to add new columns!
    # 1. Job Matches Table (Keeping this as is)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS job_matches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_name TEXT,
            job_title TEXT,
            location TEXT,
            job_link TEXT,
            match_score INTEGER,
            decision TEXT,
            bridge_tool TEXT,
            days_to_learn INTEGER,
            hiring_velocity TEXT,
            resume_tweak TEXT,
            raw_description TEXT,
            interview_wait_time TEXT,
            date_scanned TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 2. User Profile Table (THE UPDATE)
    print("Refreshing the 'user_profile' table...")
    
    # We DROP the old one first to clear out the wrong columns
    cursor.execute("DROP TABLE IF EXISTS user_profile")
    
    # Now we build it correctly for the app
    # Note: Use underscores (resume_text) instead of spaces!
    cursor.execute('''
        CREATE TABLE user_profile (
            id INTEGER PRIMARY KEY DEFAULT 1,
            resume_text TEXT,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()
    print("✅ Database Fully Synced! You're ready to run app.py.")

if __name__ == "__main__":
    setup_database()