import os
import pymupdf 
from google import genai
from google.genai import types # Added for versioning control

# 1. SETUP: Replace with your actual Gemini API Key
API_KEY = "AIzaSyCnfZmjDEJfyOE3VoTlNIPy3tf1Pakb9rQ"
# We force 'v1' to avoid the 'v1beta' 404 issues you saw
client = genai.Client(
    api_key=API_KEY,
    http_options={'api_version': 'v1'}
)

def get_target_file():
    """Strictly asks for a path and validates it."""
    while True:
        user_input = input("\nEnter the full path to your resume file (or the folder containing it): ").strip('"').strip("'")
        
        if not os.path.exists(user_input):
            print(f"Error: The path '{user_input}' does not exist. Please try again.")
            continue
            
        # Case 1: User provided a direct file path
        if os.path.isfile(user_input):
            if user_input.lower().endswith('.pdf'):
                return user_input
            else:
                print("Error: The file must be a PDF.")
                continue
                
        # Case 2: User provided a folder path
        if os.path.isdir(user_input):
            pdfs = [f for f in os.listdir(user_input) if f.lower().endswith('.pdf')]
            if not pdfs:
                print(f"No PDFs found in folder: {user_input}")
                continue
            
            print(f"\nFound {len(pdfs)} PDFs in that folder:")
            for i, f in enumerate(pdfs):
                print(f"{i+1}. {f}")
            
            choice = input("\nSelect a number to use that file (or 'q' to enter a new path): ")
            if choice.lower() == 'q':
                continue
            if choice.isdigit() and 1 <= int(choice) <= len(pdfs):
                return os.path.join(user_input, pdfs[int(choice)-1])
            else:
                print("Invalid selection.")

def extract_resume_text(pdf_path):
    """Extracts text from the validated path."""
    try:
        text = ""
        with pymupdf.open(pdf_path) as doc:
            for page in doc:
                text += page.get_text()
        return text
    except Exception as e:
        print(f"Extraction Error: {e}")
        return None

def build_dynamic_profile(resume_text):
    """AI reasoning based on your provided resume."""
    prompt = f"""
    Analyze this resume text for Ranjeeta. Build a 'Conceptual Skill Map'.
    
    RESUME DATA: {resume_text}
    
    Focus on:
    - Primary Tech Stack (Python, SQL, AWS, PySpark, Databricks, Terraform).
    - Conceptual Strengths (ETL/ELT pipeline design, Data Lake/Warehouse architecture).
    - Learning Velocity (Based on her ability to automate workflows and optimize query latency).
    """
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        return response.text
    except Exception as e:
        return f"AI Error: {e}"

if __name__ == "__main__":
    print("--- JOB PILOT: DYNAMIC ONBOARDING ---")
    
    final_path = get_target_file()
    raw_text = extract_resume_text(final_path)
    
    if raw_text:
        print(f"\nFile Loaded: {final_path}")
        print("AI is now generating your conceptual profile...")
        profile_summary = build_dynamic_profile(raw_text)
        
        # Save analysis for the next step (The Matcher)
        with open("dynamic_profile.txt", "w", encoding="utf-8") as f:
            f.write(profile_summary)
            
        print("\n--- ANALYSIS COMPLETE ---")
        print(profile_summary)