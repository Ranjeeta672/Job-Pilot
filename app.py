import streamlit as st
import sqlite3
import pandas as pd
import os
import asyncio
import json
from pypdf import PdfReader
from docx import Document
from playwright.async_api import async_playwright
from google import genai
from googlesearch import search
import sys

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

# --- 1. CONFIG & AI SETUP ---
API_KEY = "AIzaSyCnfZmjDEJfyOE3VoTlNIPy3tf1Pakb9rQ"
client = genai.Client(api_key=API_KEY, http_options={'api_version': 'v1'})

st.set_page_config(page_title="Ranjeeta's Job Pilot", layout="wide")

# --- 2. DATABASE & FILE UTILITIES ---

def get_db_connection():
    return sqlite3.connect('jobs.db')

def update_user_profile(new_text):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO user_profile (id, resume_text, last_updated) VALUES (1, ?, datetime('now'))", (new_text,))
    conn.commit()
    conn.close()

def get_current_profile():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT resume_text, last_updated FROM user_profile WHERE id = 1")
    row = cursor.fetchone()
    conn.close()
    return row if row else (None, None)

def extract_text_from_file(uploaded_file):
    text = ""
    if uploaded_file.type == "application/pdf":
        reader = PdfReader(uploaded_file)
        for page in reader.pages:
            text += page.extract_text()
    elif uploaded_file.type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        doc = Document(uploaded_file)
        for para in doc.paragraphs:
            text += para.text + "\n"
    return text

def get_ai_analysis(job_text, resume_text, research_text=""):
    prompt = f"""
    Analyze Ranjeeta's resume against this job.
    RESUME: {resume_text}
    JOB: {job_text}
    RESEARCH: {research_text}

    TASK:
    1. Identify the ONE tool/skill Ranjeeta is missing (the Bridge Tool).
    2. Calculate 'days_to_learn': How many days of study (2hrs/day) to reach 'Interview Ready' level?
    3. Compare 'days_to_learn' with 'hiring_velocity'. If it's an 'Immediate Joiner' role and 
    learning takes 15 days, suggest if it's realistic.
    
    OUTPUT JSON ONLY:
    {{
    "match_score": int,
    "decision": "Apply"|"Skip",
    "bridge_tool": "string",
    "days_to_learn": int (MUST be a number, e.g. 7, 10, 15),
    "hiring_velocity": "Immediate"|"Standard"|"Slow",
    "resume_tweak": "One sentence specific advice",
    "interview_wait_time": "e.g. 5-7 days"
    }}
    """
    try:
        response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        clean_json = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(clean_json)
    except: return None
def get_company_insights(company_name):
    """Searches Google for hiring timelines to inform the learning bridge."""
    query = f"{company_name} hiring process interview timeline"
    results = []
    try:
        # This requires: pip install googlesearch-python
        from googlesearch import search
        for j in search(query, num=3, stop=3, pause=2):
            results.append(j)
    except:
        return "No specific hiring data found."
    return " ".join(results)

# --- 3. THE SCRAPER ENGINE ---

# --- 3. THE SCRAPER ENGINE ---

async def run_job_scan(resume_text):
    async with async_playwright() as p:
        user_data_dir = os.path.join(os.getcwd(), "bot_data")
        context = await p.chromium.launch_persistent_context(user_data_dir, headless=True, channel="chrome")
        page = context.pages[0]
        
        search_url = "https://www.linkedin.com/jobs/search/?f_E=2&f_JT=F&f_TPR=r86400&keywords=Data%20Engineer"
        await page.goto(search_url, wait_until="domcontentloaded")
        
        card_selector = ".job-card-container--clickable"
        await page.wait_for_selector(card_selector)
        
        conn = get_db_connection()
        cursor = conn.cursor()
        status_bar = st.empty()

        # --- START OF NEW DYNAMIC LOOP ---
        job_index = 0
        max_jobs = 40 # Scans up to 40 jobs to find the best matches
        
        while job_index < max_jobs:
            status_bar.write(f"Analyzing Job #{job_index + 1}...")
            job_card = page.locator(card_selector).nth(job_index)
            
            if not await job_card.is_visible(): 
                break
            
            await job_card.click()
            await asyncio.sleep(4)
            
            # 1. CAPTURE THE LINK IMMEDIATELY
            job_link = page.url 

            # 2. EXTRACT DETAILS
            title = await page.locator(".job-details-jobs-unified-top-card__job-title").inner_text()
            company = await page.locator(".job-details-jobs-unified-top-card__company-name").inner_text()
            
            # Using your refined Location Logic
            try:
                spans = await page.locator(".job-details-jobs-unified-top-card__primary-description span").all_inner_texts()
                if spans:
                    location_candidates = [s.strip() for s in spans if len(s.strip()) > 3 and "·" not in s]
                    location = location_candidates[0] if location_candidates else "Location Unspecified"
                else:
                    raw_text = await page.locator(".job-details-jobs-unified-top-card__primary-description").inner_text(timeout=3000)
                    location = raw_text.split('·')[0].strip() if '·' in raw_text else raw_text.strip()
            except:
                location = "Location Unspecified"

            # 3. DUPLICATE CHECK
            cursor.execute("SELECT id FROM job_matches WHERE company_name = ? AND job_title = ?", (company.strip(), title.strip()))
            if cursor.fetchone(): 
                job_index += 1
                continue

            # 4. GET FULL DESCRIPTION
            try:
                see_more = page.locator("button:has-text('See more')").first
                await see_more.click()
                await asyncio.sleep(1)
            except: pass
            
            job_text = await page.locator(".jobs-description__content").inner_text()
            
            # 5. AI ANALYSIS & RESEARCH
            research_data = get_company_insights(company.strip())
            analysis = get_ai_analysis(job_text, resume_text, research_data)

            # 6. FILTER & SAVE (80%+ ONLY)
            if analysis and analysis['match_score'] >= 80:
                cursor.execute('''
                    INSERT INTO job_matches (
                        company_name, job_title, location, job_link, match_score, decision, 
                        bridge_tool, days_to_learn, hiring_velocity, resume_tweak, 
                        raw_description, interview_wait_time, date_scanned
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                ''', (
                    company.strip(), title.strip(), location, job_link,
                    analysis['match_score'], analysis['decision'], 
                    analysis['bridge_tool'], analysis['days_to_learn'], 
                    analysis['hiring_velocity'], analysis['resume_tweak'], 
                    job_text, analysis['interview_wait_time']
                ))
                conn.commit()
            
            job_index += 1
        # --- END OF LOOP ---

        conn.close()
        await context.close()
        status_bar.success("✅ Scan complete! Check your dashboard for 80%+ matches.")
# --- 4. THE UI LAYOUT ---
# 1. Initialize a simple memory for the session
if "resume_processed" not in st.session_state:
    st.session_state.resume_processed = False
# Sidebar: Identity & Resume Management
st.sidebar.title("👤 Candidate Profile")
st.sidebar.info("**Ranjeeta Sahoo**\n\nData Engineer")
st.sidebar.write("---")

saved_resume, last_updated = get_current_profile()

if saved_resume:
    st.sidebar.success(f"✅ Resume Active\n(Last updated: {last_updated})")
else:
    st.sidebar.warning("⚠️ No Resume in Database")

st.sidebar.header("📁 Resume Center")
uploaded_file = st.sidebar.file_uploader("Update Resume (PDF/DOCX)", type=["pdf", "docx"])
# 2. Use the sidebar spinner here
if uploaded_file and not st.session_state.resume_processed:
    with st.sidebar.spinner("Saving your resume..."):
        new_resume_text = extract_text_from_file(uploaded_file)
        update_user_profile(new_resume_text)
        # Record that we are done so it doesn't loop
        st.session_state.resume_processed = True
    st.rerun()
# Reset the memory if the file is removed
if not uploaded_file:
    st.session_state.resume_processed = False

# The Scan Button: Uses DB resume if no new upload is present
if saved_resume:
    if st.sidebar.button("🚀 Start New Job Scan"):
        asyncio.run(run_job_scan(saved_resume))

# Main Dashboard
st.title("Ranjeeta's Job Pilot")
st.markdown("---")

def get_clean_df():
    conn = get_db_connection()
    df = pd.read_sql("SELECT * FROM job_matches ORDER BY date_scanned DESC", conn)
    conn.close()
    return df.drop_duplicates(subset=['company_name', 'job_title'])

data = get_clean_df()

if not data.empty:
    # 1. THE 80% FILTER: Only keep high-quality matches
    high_match_data = data[data['match_score'] >= 80]

    if not high_match_data.empty:
        # 2. Location Filter (based on high-match jobs only)
        locations = ["All"] + sorted(high_match_data['location'].unique().tolist())
        selected_location = st.selectbox("Filter by Location:", locations)

        if selected_location != "All":
            display_data = high_match_data[high_match_data['location'] == selected_location]
        else:
            display_data = high_match_data

        # 3. Top Matches Table with Clickable Links
        if not display_data.empty:
            st.subheader("High-Priority Matches (80%+)")
            
            # Create a copy to format the 'Apply' link without breaking the original data
            table_df = display_data.copy()
            table_df['Apply'] = table_df['job_link'].apply(lambda x: f"[Click to Apply]({x})")
            
            display_cols = ['company_name', 'job_title', 'location', 'match_score', 'Apply', 'date_scanned']
            
            # Use st.write with to_markdown to make the links clickable
            st.write(table_df[display_cols].head(10).to_markdown(index=False))

            st.markdown("---")

            # 4. Mentor Deep Analysis
            st.subheader("Mentor Deep Analysis")
            job_labels = (display_data['company_name'] + " - " + display_data['job_title']).tolist()
            selected_label = st.selectbox("Pick a job to see the detailed match breakdown:", job_labels)
            
            job_info = display_data[(display_data['company_name'] + " - " + display_data['job_title']) == selected_label].iloc[0]
            
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Match Score", f"{job_info['match_score']}%")
                st.write(f"**Hiring Speed:** {job_info['hiring_velocity']}")
                st.write(f"**Target Learning Time:** {job_info['days_to_learn']} Days")
                st.write(f"**Bridge Tool:** `{job_info['bridge_tool']}`")

            with col2:
                st.write("**Hiring Insights:**")
                st.success(f"Typically takes {job_info['interview_wait_time']} for the interview process.")
                st.write(f"**Direct Link:** [Open LinkedIn Page]({job_info['job_link']})")

            with st.expander("View Full Job Description"):
                st.write(job_info['raw_description'])
        else:
            st.warning(f"No 80%+ matches found in {selected_location}.")
    else:
        st.info("No 80%+ matches found yet. Start a new scan to find better opportunities!")

else:
    st.info("Upload your resume in the sidebar to begin your journey!")