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

# --- 1. CONFIGURATION & AI SETUP ---
API_KEY = "YOUR_API_KEY_HERE"
client = genai.Client(api_key=API_KEY, http_options={'api_version': 'v1'})

st.set_page_config(page_title="Ranjeeta's Job Pilot", layout="wide")

# --- 2. UTILITY FUNCTIONS ---

def extract_text_from_file(uploaded_file):
    """Extracts text from PDF or DOCX resumes."""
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
    """Calls Gemini 2.5-Flash to compare resume vs job."""
    prompt = f"Compare this resume to the job description. RESUME: {resume_text} JOB: {job_text} OUTPUT JSON ONLY: {{'match_score': int, 'decision': 'Apply'|'Skip'|'Learn', 'bridge_tool': 'string', 'resume_tweak': 'string'}}"
    try:
        response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        clean_json = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(clean_json)
    except: return None

async def run_scraper_logic(resume_text):
    """The logic formerly in job_navigator.py, now inside the web app."""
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

        status_text = st.empty() # UI placeholder for progress
        
        for i in range(5):
            status_text.write(f"🔄 Scanning Job #{i+1}...")
            job_card = page.locator(card_selector).nth(i)
            if not await job_card.is_visible(): break
            
            await job_card.click()
            await asyncio.sleep(4)

            title = await page.locator(".job-details-jobs-unified-top-card__job-title").inner_text()
            company = await page.locator(".job-details-jobs-unified-top-card__company-name").inner_text()
            
            # Deduplication Check
            cursor.execute("SELECT id FROM job_matches WHERE company_name = ? AND job_title = ?", (company.strip(), title.strip()))
            if cursor.fetchone():
                continue

            # Expand and Scrape
            try:
                see_more = page.locator("button:has-text('See more')").first
                await see_more.click()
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
        status_text.success("✅ Scan Complete!")

# --- 3. THE UI LAYOUT ---

st.sidebar.header("📁 Resume Upload")
uploaded_file = st.sidebar.file_uploader("Upload your latest Resume", type=["pdf", "docx"])

if uploaded_file:
    st.sidebar.success("Resume Loaded!")
    if st.sidebar.button("🔍 Start Job Scan"):
        resume_content = extract_text_from_file(uploaded_file)
        # We run the async scraper inside the Streamlit button
        asyncio.run(run_scraper_logic(resume_content))

# --- 4. DISPLAY RESULTS ---

st.title("🚀 Career Command Center")

conn = sqlite3.connect('jobs.db')
# We only pull fresh unique jobs
df = pd.read_sql("SELECT * FROM job_matches WHERE date_scanned >= datetime('now', '-1 day') ORDER BY match_score DESC", conn)
conn.close()

if not df.empty:
    st.subheader("🎯 Top Matches")
    st.table(df.drop_duplicates(subset=['company_name', 'job_title']).head(5))
    
    st.markdown("---")
    selected_job = st.selectbox("Deep Analysis:", (df['company_name'] + " - " + df['job_title']).unique())
    # ... (the rest of your detail view logic here)
else:
    st.info("Upload your resume and click 'Start Job Scan' to see your matches!")