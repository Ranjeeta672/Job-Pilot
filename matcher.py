import os
from google import genai

# 1. SETUP: Use your Gemini API Key
API_KEY = "AIzaSyCnfZmjDEJfyOE3VoTlNIPy3tf1Pakb9rQ"
client = genai.Client(api_key=API_KEY, http_options={'api_version': 'v1'})

def run_matcher():
    # Load your AI-generated Dynamic Profile
    try:
        with open("dynamic_profile.txt", "r", encoding="utf-8") as f:
            user_profile = f.read()
    except FileNotFoundError:
        print("Error: dynamic_profile.txt not found. Run agent_dynamic.py first!")
        return

    # Load the Job Description you scraped
    try:
        with open("raw_job.txt", "r", encoding="utf-8") as f:
            job_desc = f.read()
    except FileNotFoundError:
        print("Error: raw_job.txt not found. Run scrape_job.py first!")
        return

    # 2. THE "MENTOR" PROMPT
    # This tells the AI to use your specific 'Conceptual Strengths' [cite: 48, 57]
    prompt = f"""
    You are Ranjeeta's Senior Career Mentor. 
    Compare her 'Conceptual Skill Map' against the 'Job Description' (JD) below.

    RANJEETA'S PROFILE:
    {user_profile}

    JOB DESCRIPTION:
    {job_desc}

    YOUR TASK (Think like a human):
    1. THE EXPERIENCE TRAP: Find the TRUE YOE required in the text. Is it a hard 'Skip'?
    2. THE 15-DAY BRIDGE: If they want Tableau/GCP and she knows PowerBI/AWS, treat it as an 80% match. [cite: 59]
    3. THE VERDICT: Give a score (0-100) and a human-like 'Next Step'.

    OUTPUT FORMAT:
    - Match Score: [0-100]%
    - Why this score?: (1 short sentence)
    - The 'Bridge': (What 1 tool should she learn in 15 days to be perfect?)
    - Resume Tweak: (What 1 specific keyword should she add?) [cite: 58]
    - Decision: [APPLY / SKIP / LEARN & APPLY]
    """

    print("Analysing match... (Thinking like a mentor)")
    
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )
    
    print("\n" + "="*30)
    print("      MATCH ANALYSIS RESULT")
    print("="*30)
    print(response.text)

if __name__ == "__main__":
    run_matcher()