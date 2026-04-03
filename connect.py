import asyncio
from playwright.async_api import async_playwright

async def run():
    async with async_playwright() as p:
        # REPLACE THIS PATH with the one you found in step 3
        user_data_dir = r'C:\Users\ASUS\AppData\Local\Google\Chrome\User Data'
        
        # This opens your REAL Chrome profile
        context = await p.chromium.launch_persistent_context(
            user_data_dir,
            headless=False, # We want to see the window open
            channel="chrome", # Use your actual Chrome browser
            args=["--profile-directory=Default"] # Usually 'Default'
        )
        
        page = context.pages[0]
        await page.goto("https://www.linkedin.com/feed/")
        
        print("If you see your LinkedIn feed without a login screen, Step 1 is a SUCCESS!")
        await asyncio.sleep(10) # Keep it open for 10 seconds to check
        await context.close()

asyncio.run(run())