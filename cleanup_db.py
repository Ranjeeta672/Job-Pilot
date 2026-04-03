import sqlite3

def remove_stale_duplicates():
    conn = sqlite3.connect('jobs.db')
    cursor = conn.cursor()

    print("Cleaning up old duplicate records...")
    
    # This SQL logic keeps only the 'latest' entry (highest ID) 
    # for every unique Company + Title combination.
    cleanup_query = """
    DELETE FROM job_matches 
    WHERE id NOT IN (
        SELECT MAX(id) 
        FROM job_matches 
        GROUP BY company_name, job_title
    );
    """
    
    cursor.execute(cleanup_query)
    deleted_count = cursor.rowcount
    conn.commit()
    conn.close()
    
    print(f"✅ Success! Removed {deleted_count} duplicate records from your database.")

if __name__ == "__main__":
    remove_stale_duplicates()