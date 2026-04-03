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

def get_ai_analysis(job_text, resume_text):
    prompt = f"Analyze this resume for this job. RESUME: {resume_text} JOB: {job_text} OUTPUT JSON ONLY: {{'match_score': int, 'decision': 'Apply'|'Skip'|'Learn', 'bridge_tool': 'string', 'resume_tweak': 'string'}}"
    try:
        response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        clean_json = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(clean_json)
    except: return None

# --- 3. THE SCRAPER ENGINE ---

async def run_job_scan(resume_text):
    async with async_playwright() as p:
        user_data_dir = os.path.join(os.getcwd(), "bot_data")
        context = await p.chromium.launch_persistent_context(user_data_dir, headless=False, channel="chrome")
        page = context.pages[0]
        
        search_url = "https://www.linkedin.com/jobs/search/?f_E=2&f_JT=F&f_TPR=r86400&keywords=Data%20Engineer"
        await page.goto(search_url, wait_until="domcontentloaded")
        
        card_selector = ".job-card-container--clickable"
        await page.wait_for_selector(card_selector)
        
        conn = get_db_connection()
        cursor = conn.cursor()
        status_bar = st.empty()
        
        for i in range(5):
            status_bar.write(f"🔄 Analyzing Job #{i+1}...")
            job_card = page.locator(card_selector).nth(i)
            if not await job_card.is_visible(): break
            
            await job_card.click()
            await asyncio.sleep(4)

            title = await page.locator(".job-details-jobs-unified-top-card__job-title").inner_text()
            company = await page.locator(".job-details-jobs-unified-top-card__company-name").inner_text()
            
            cursor.execute("SELECT id FROM job_matches WHERE company_name = ? AND job_title = ?", (company.strip(), title.strip()))
            if cursor.fetchone(): continue

            try:
                see_more = page.locator("button:has-text('See more')").first
                await see_more.click()
                await asyncio.sleep(1)
            except: pass
            
            job_text = await page.locator(".jobs-description__content").inner_text()
            analysis = get_ai_analysis(job_text, resume_text)

            if analysis:
                cursor.execute('''
                    INSERT INTO job_matches (company_name, job_title, match_score, decision, bridge_tool, resume_tweak, raw_description, date_scanned)
                    VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
                ''', (company.strip(), title.strip(), analysis['match_score'], analysis['decision'], 
                      analysis['bridge_tool'], analysis['resume_tweak'], job_text))
                conn.commit()

        conn.close()
        await context.close()
        status_bar.success("✅ Fresh scan complete! Refresh data to see new matches.")

# --- 4. THE UI LAYOUT ---

# Sidebar: Identity & Resume Management
st.sidebar.title("👤 Candidate Profile")
st.sidebar.info("**Ranjeeta Sahoo**\n\nData Engineer | Metallurgy")
st.sidebar.write("---")

saved_resume, last_updated = get_current_profile()

if saved_resume:
    st.sidebar.success(f"✅ Resume Active\n(Last updated: {last_updated})")
else:
    st.sidebar.warning("⚠️ No Resume in Database")

st.sidebar.header("📁 Resume Center")
uploaded_file = st.sidebar.file_uploader("Update Resume (PDF/DOCX)", type=["pdf", "docx"])

if uploaded_file:
    new_resume_text = extract_text_from_file(uploaded_file)
    update_user_profile(new_resume_text)
    st.sidebar.success("Resume updated successfully!")
    st.rerun()

# The Scan Button: Uses DB resume if no new upload is present
if saved_resume:
    if st.sidebar.button("🚀 Start New Job Scan"):
        asyncio.run(run_job_scan(saved_resume))

# Main Dashboard
st.title("🚀 Ranjeeta's Job Pilot")
st.markdown("---")

def get_clean_df():
    conn = get_db_connection()
    df = pd.read_sql("SELECT * FROM job_matches ORDER BY date_scanned DESC", conn)
    conn.close()
    return df.drop_duplicates(subset=['company_name', 'job_title'])

data = get_clean_df()

if not data.empty:
    # 1. CLEAN TABLE (Only the important columns)
    st.subheader("🎯 Top 5 Matches (At-a-Glance)")
    display_cols = ['company_name', 'job_title', 'match_score', 'decision', 'date_scanned']
    
    def color_score(val):
        color = 'green' if val >= 80 else 'orange' if val >= 60 else 'red'
        return f'color: {color}; font-weight: bold'
    
    st.table(data[display_cols].head(5).style.map(color_score, subset=['match_score']))

    st.markdown("---")

    # 2. DEEP ANALYSIS DROPDOWN (Restored!)
    st.subheader("🔍 Mentor Deep Analysis")
    job_labels = (data['company_name'] + " - " + data['job_title']).tolist()
    selected_label = st.selectbox("Pick a job to see the detailed match breakdown:", job_labels)
    
    # Filter specific job info
    job_info = data[(data['company_name'] + " - " + data['job_title']) == selected_label].iloc[0]
    
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Match Score", f"{job_info['match_score']}%")
        st.write(f"**Decision:** {job_info['decision']}")
        st.write(f"**15-Day Learning Bridge:** `{job_info['bridge_tool']}`")

    with col2:
        st.write("**💡 Resume Tweak Advice:**")
        st.info(job_info['resume_tweak'])

    with st.expander("📄 View Full Job Description"):
        st.write(job_info['raw_description'])

else:
    st.info("Upload your resume in the sidebar to begin your journey!")