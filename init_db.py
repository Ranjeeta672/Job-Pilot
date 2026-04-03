import sqlite3

def setup_database():
    # This creates a file named 'jobs.db' in your folder
    conn = sqlite3.connect('jobs.db')
    cursor = conn.cursor()

    # Create the table schema
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS job_matches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_name TEXT,
            job_title TEXT,
            match_score INTEGER,
            decision TEXT,
            bridge_tool TEXT,
            resume_tweak TEXT,
            raw_description TEXT,
            date_scanned TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
                   create table if not exists user_profile (
                   id INTEGER primary key default 1,
                   resume text Text,
                   last updated TIMESTAMP CURRENT TIMESTAMP)
                   ''')
    
    conn.commit()
    conn.close()
    print("Database updated: Added 'user_profile' table.")

if __name__ == "__main__":
    setup_database()