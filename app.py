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
API_KEY = "YOUR_API_KEY_HERE"
client = genai.Client(api_key=API_KEY, http_options={'api_version': 'v1'})

st.set_page_config(page_title="Ranjeeta's Job Pilot", layout="wide")

# --- 2. DATABASE & FILE UTILITIES ---

def update_user_profile(new_text):
    """Saves parsed resume to DB (replaces the text file)."""
    conn = sqlite3.connect('jobs.db')
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO user_profile (id, resume_text, last_updated) VALUES (1, ?, datetime('now'))", (new_text,))
    conn.commit()
    conn.close()

def get_current_profile():
    """Pulls the latest resume from DB for the AI to use."""
    conn = sqlite3.connect('jobs.db')
    cursor = conn.cursor()
    cursor.execute("SELECT resume_text FROM user_profile WHERE id = 1")
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None

def extract_text_from_file(uploaded_file):
    """Reads PDF/DOCX and returns strings."""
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
    """The 'Brain' that compares your resume to the job."""
    prompt = f"Analyze this resume for this job. RESUME: {resume_text} JOB: {job_text} OUTPUT JSON ONLY: {{'match_score': int, 'decision': 'Apply'|'Skip'|'Learn', 'bridge_tool': 'string', 'resume_tweak': 'string'}}"
    try:
        response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        clean_json = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(clean_json)
    except: return None

# --- 3. THE SCRAPER (Logic moved from job_navigator.py) ---

async def run_job_scan(resume_text):
    """The automated scraper loop."""
    async with async_playwright() as p:
        user_data_dir = os.path.join(os.getcwd(), "bot_data")
        context = await p.chromium.launch_persistent_context(user_data_dir, headless=False, channel="chrome")
        page = context.pages[0]
        
        search_url = "https://www.linkedin.com/jobs/search/?f_E=2&f_JT=F&f_TPR=r86400&keywords=Data%20Engineer"
        await page.goto(search_url, wait_until="domcontentloaded")
        
        card_selector = ".job-card-container--clickable"
        await page.wait_for_selector(card_selector)
        
        conn = sqlite3.connect('jobs.db')
        cursor = conn.cursor()

        status_bar = st.empty() # Placeholder for UI progress
        
        for i in range(5):
            status_bar.write(f"🔄 Processing Job #{i+1}...")
            job_card = page.locator(card_selector).nth(i)
            if not await job_card.is_visible(): break
            
            await job_card.click()
            await asyncio.sleep(4)

            title = await page.locator(".job-details-jobs-unified-top-card__job-title").inner_text()
            company = await page.locator(".job-details-jobs-unified-top-card__company-name").inner_text()
            
            # Skip if already in DB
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
                    INSERT INTO job_matches (company_name, job_title, match_score, decision, bridge_tool, date_scanned)
                    VALUES (?, ?, ?, ?, ?, datetime('now'))
                ''', (company.strip(), title.strip(), analysis['match_score'], analysis['decision'], analysis['bridge_tool']))
                conn.commit()

        conn.close()
        await context.close()
        status_bar.success("✅ Job Scan Finished!")

# --- 4. THE WEB INTERFACE (Streamlit) ---

st.sidebar.header("📁 Resume Center")
uploaded_file = st.sidebar.file_uploader("Upload PDF/DOCX Resume", type=["pdf", "docx"])

# If a user uploads a file, we parse it and save it to the DB immediately
if uploaded_file:
    parsed_resume = extract_text_from_file(uploaded_file)
    update_user_profile(parsed_resume)
    st.sidebar.success("Resume Synced to DB!")
    
    if st.sidebar.button("🚀 Start LinkedIn Scan"):
        # We pull the resume back out of the DB to pass it to the scraper
        saved_resume = get_current_profile()
        asyncio.run(run_job_scan(saved_resume))

st.title("🚀 Ranjeeta's Job Pilot")
st.markdown("---")

# Pull results from DB to show in the table
def get_display_data():
    conn = sqlite3.connect('jobs.db')
    df = pd.read_sql("SELECT * FROM job_matches WHERE date_scanned >= datetime('now', '-1 day') ORDER BY match_score DESC", conn)
    conn.close()
    return df.drop_duplicates(subset=['company_name', 'job_title'])

data = get_display_data()
if not data.empty:
    st.subheader("🎯 Top Matches Found")
    st.table(data.head(5))
else:
    st.info("Upload your resume and click 'Start LinkedIn Scan' to begin.")