import asyncio
import sqlite3
import os
import json
from playwright.async_api import async_playwright
from google import genai

# --- 1. CONFIGURATION ---
API_KEY = "AIzaSyCnfZmjDEJfyOE3VoTlNIPy3tf1Pakb9rQ"
# Force V1 and use the stable 2026 model
client = genai.Client(api_key=API_KEY, http_options={'api_version': 'v1'})

def get_ai_analysis(job_text, profile_text):
    """AI Mentor logic for Ranjeeta's career path."""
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
        # Using 2.5-flash for 2026 performance
        response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        clean_json = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(clean_json)
    except Exception as e:
        print(f"AI Error: {e}")
        return None

async def navigate_and_pick_job():
    # Load your profile text
    with open("dynamic_profile.txt", "r", encoding="utf-8") as f:
        my_profile = f.read()

    async with async_playwright() as p:
        user_data_dir = os.path.join(os.getcwd(), "bot_data")
        context = await p.chromium.launch_persistent_context(user_data_dir, headless=False, channel="chrome")
        page = context.pages[0]
        
        # Applying your filters: Entry-level, Full-time
        search_url = "https://www.linkedin.com/jobs/search/?f_E=2&f_JT=F&f_TPR=r86400&keywords=Data%20Engineer"
        
        try:
            print("Navigating to LinkedIn...")
            await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
            
            card_selector = ".job-card-container--clickable"
            await page.wait_for_selector(card_selector, timeout=20000)

            conn = sqlite3.connect('jobs.db')
            cursor = conn.cursor()

            # Iterate by Index to remain resilient to LinkedIn's UI changes
            for i in range(5): 
                print(f"\n--- Processing Job #{i+1} ---")
                
                # Re-fetch the nth card to avoid "Stale Element" errors
                job_card = page.locator(card_selector).nth(i)
                
                if not await job_card.is_visible():
                    print("No more jobs visible.")
                    break
                
                await job_card.scroll_into_view_if_needed()
                await job_card.click()
                await asyncio.sleep(5) # Allow the detail pane to load

                try:
                    # 1. SCRAPE CORE INFO
                    title = await page.locator(".job-details-jobs-unified-top-card__job-title").inner_text()
                    company = await page.locator(".job-details-jobs-unified-top-card__company-name").inner_text()
                    
                    # 2. DEDUPLICATION CHECK (New Logic Added Here)
                    # We check the DB before doing the 'See more' or AI work 
                    cursor.execute('''
                        SELECT id FROM job_matches 
                        WHERE company_name = ? AND job_title = ?
                    ''', (company.strip(), title.strip()))

                    if cursor.fetchone():
                        print(f"⏩ Skipping {company.strip()}: Already exists in your Career Command Center.")
                        continue # Skip to the next job in the loop

                    # 3. IF NEW, PROCEED TO ANALYSIS
                    see_more = page.locator("button:has-text('See more')").first
                    if await see_more.is_visible():
                        await see_more.click()
                        await asyncio.sleep(1)
                    
                    job_text = await page.locator(".jobs-description__content").inner_text()

                    # Run AI Matcher
                    analysis = get_ai_analysis(job_text, my_profile)

                    if analysis:
                        cursor.execute('''
                            INSERT INTO job_matches (company_name, job_title, match_score, decision, bridge_tool, resume_tweak, raw_description)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                        ''', (company.strip(), title.strip(), analysis['match_score'], 
                              analysis['decision'], analysis['bridge_tool'], analysis['resume_tweak'], job_text))
                        conn.commit()
                        print(f"✅ Success: {company.strip()} | Match: {analysis['match_score']}%")

                except Exception as inner_e:
                    print(f"⚠️ Job #{i+1} failed: {inner_e}")
                    continue

            conn.close()
            print("\nLoop Finished. Your database is now up to date.")
                
        except Exception as e:
            print(f"Critical Error: {e}")

        await context.close()

if __name__ == "__main__":
    asyncio.run(navigate_and_pick_job())