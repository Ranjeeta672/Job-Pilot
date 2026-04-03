import streamlit as st
import sqlite3
import pandas as pd

st.set_page_config(page_title="Ranjeeta's Job Pilot", layout="wide")

# --- 1. UTILITY FUNCTIONS (Defined first to avoid warnings) ---

def color_score(val):
    """Applies green/orange/red formatting based on match percentage."""
    color = 'green' if val >= 80 else 'orange' if val >= 60 else 'red'
    return f'color: {color}; font-weight: bold'

def get_data():
    """ETL: Pulls only unique jobs from the last 24 hours."""
    conn = sqlite3.connect('jobs.db')
    query = """
    SELECT company_name, job_title, match_score, decision, bridge_tool, date_scanned 
    FROM job_matches 
    WHERE date_scanned >= datetime('now', '-1 day')
    ORDER BY match_score DESC
    """
    df = pd.read_sql(query, conn)
    conn.close()
    # Ensure we only keep the best version of each job for the UI
    return df.drop_duplicates(subset=['company_name', 'job_title'])

# --- 2. SIDEBAR & HEADER ---

st.title("🚀 Data Engineer Job Pilot")
st.markdown("---")

st.sidebar.header("User Profile")
st.sidebar.info("Candidate: Ranjeeta Sahoo")
st.sidebar.write("Core Stack: Python, SQL, AWS, PySpark")

if st.sidebar.button("🔄 Refresh Dashboard"):
    st.rerun()

# --- 3. MAIN DASHBOARD LOGIC ---

try:
    df = get_data()
    
    if df.empty:
        st.warning("⚠️ No fresh jobs found. Run 'job_navigator.py' to fetch new data!")
    else:
        # TOP MATCHES TABLE
        st.subheader("🎯 Top 5 Best Matches (Last 24h)")
        # Display the top 5 with the color formatting
        st.table(df.head(5).style.map(color_score, subset=['match_score']))

        st.markdown("---")
        
        # DEEP ANALYSIS SECTION
        st.subheader("🔍 Mentor Analysis")
        
        # Create the selection list from the unique dataframe
        job_display_names = (df['company_name'] + " - " + df['job_title']).tolist()
        selected_label = st.selectbox("Pick a job to see the 'Human-like' reasoning:", job_display_names)
        
        # Filter the data for the selected job
        job_info = df[(df['company_name'] + " - " + df['job_title']) == selected_label].iloc[0]
        
        # UI Layout for details
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Match Score", f"{job_info['match_score']}%")
            st.write(f"**Final Verdict:** {job_info['decision']}")
        
        with col2:
            st.write(f"**15-Day Learning Bridge:** `{job_info['bridge_tool']}`")
            st.write(f"**Last Scanned:** {job_info['date_scanned']}")

        st.success(f"💡 **Mentor Logic:** This role is a {job_info['match_score']}% match. It aligns with your Python/AWS expertise—make sure to mention your pipeline optimizations in the interview!")

except Exception as e:
    st.error(f"Error loading dashboard: {e}")