import asyncio
import os
from playwright.async_api import async_playwright

async def run():
    async with async_playwright() as p:
        # This creates a private 'brain' for your bot in this folder
        current_dir = os.getcwd()
        user_data_dir = os.path.join(current_dir, "bot_data")
        
        # This opens a NEW, SEPARATE Chrome window
        context = await p.chromium.launch_persistent_context(
            user_data_dir,
            headless=False, 
            channel="chrome", 
            args=["--no-sandbox"] 
        )
        
        page = context.pages[0]
        await page.goto("https://www.linkedin.com/login")
        
        print("\n--- ACTION REQUIRED ---")
        print("1. Log in to LinkedIn in the NEW window that just opened.")
        print("2. Once you see your feed, come back to this terminal and press Ctrl+C.")
        print("------------------------\n")
        
        try:
            await asyncio.Future() # This keeps the window open for you
        except KeyboardInterrupt:
            await context.close()

asyncio.run(run())