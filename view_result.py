import asyncio
import sqlite3
import os
import json
from playwright.async_api import async_playwright
from google import genai

# --- 1. CONFIGURATION ---
API_KEY = "AIzaSyCnfZmjDEJfyOE3VoTlNIPy3tf1Pakb9rQ"
# We force the V1 stable API
client = genai.Client(api_key=API_KEY, http_options={'api_version': 'v1'})

def get_ai_analysis(job_text, profile_text):
    """AI Mentor logic using the 2026 stable model."""
    prompt = f"""
    You are Ranjeeta's Career Mentor. Compare her profile to this Job Description.
    
    PROFILE: {profile_text}
    JOB: {job_text}
    
    OUTPUT JSON ONLY:
    {{
        "match_score": int,
        "decision": "Apply" | "Skip" | "Learn",
        "bridge_tool": "string",
        "resume_tweak": "string"
    }}
    """
    try:
        # HARD-CODED 2.5-FLASH to stop the 404s
        response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        clean_json = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(clean_json)
    except Exception as e:
        print(f"AI Error: {e}")
        return None

async def navigate_and_pick_job():
    # Load your profile  [cite: 18-36]
    with open("dynamic_profile.txt", "r", encoding="utf-8") as f:
        my_profile = f.read()

    async with async_playwright() as p:
        current_dir = os.getcwd()
        user_data_dir = os.path.join(current_dir, "bot_data")
        context = await p.chromium.launch_persistent_context(user_data_dir, headless=False, channel="chrome")
        page = context.pages[0]
        
        search_url = "https://www.linkedin.com/jobs/search/?f_E=2&f_JT=F&f_TPR=r86400&keywords=Data%20Engineer"
        
        try:
            print("Navigating to LinkedIn...")
            await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
            
            job_card_selector = ".job-card-container--clickable"
            await page.wait_for_selector(job_card_selector, timeout=20000)

            conn = sqlite3.connect('jobs.db')
            cursor = conn.cursor()

            # --- THE RESILIENT LOOP ---
            for i in range(5): 
                print(f"\nProcessing Job #{i+1}...")
                
                # CRITICAL: Re-find all job cards every time we start a new loop iteration
                # This prevents the 'Not attached to DOM' error.
                jobs = await page.query_selector_all(job_card_selector)
                
                if i >= len(jobs):
                    print("No more jobs found in the list.")
                    break
                
                # Scroll the job into view before clicking
                await jobs[i].scroll_into_view_if_needed()
                await jobs[i].click()
                await asyncio.sleep(5) # Wait for right pane to stabilize

                try:
                    # Get basic info
                    title_el = await page.query_selector(".job-details-jobs-unified-top-card__job-title")
                    title = await title_el.inner_text()
                    company_el = await page.query_selector(".job-details-jobs-unified-top-card__company-name")
                    company = await company_el.inner_text()
                    
                    # Expand the description
                    try:
                        see_more = page.locator("button:has-text('See more')").first
                        if await see_more.is_visible():
                            await see_more.click()
                            await asyncio.sleep(1)
                    except: pass
                    
                    job_text = await page.inner_text(".jobs-description__content")

                    # Run the Matcher
                    analysis = get_ai_analysis(job_text, my_profile)

                    if analysis:
                        cursor.execute('''
                            INSERT INTO job_matches (company_name, job_title, match_score, decision, bridge_tool, resume_tweak, raw_description)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                        ''', (company.strip(), title.strip(), analysis['match_score'], 
                              analysis['decision'], analysis['bridge_tool'], analysis['resume_tweak'], job_text))
                        conn.commit()
                        print(f"✅ Saved: {company.strip()} | Score: {analysis['match_score']}%")
                
                except Exception as inner_e:
                    print(f"⚠️ Skipping Job #{i+1} due to UI change: {inner_e}")
                    continue

            conn.close()
            print("\nLoop Complete! Open your Dashboard to see the results.")
                
        except Exception as e:
            print(f"Navigation Error: {e}")

        await context.close()

if __name__ == "__main__":
    asyncio.run(navigate_and_pick_job())