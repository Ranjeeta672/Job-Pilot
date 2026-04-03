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
    
    conn.commit()
    conn.close()
    print("Database initialized successfully: jobs.db")

if __name__ == "__main__":
    setup_database()