import asyncio
import os
from playwright.async_api import async_playwright

async def run():
    async with async_playwright() as p:
        current_dir = os.getcwd()
        user_data_dir = os.path.join(current_dir, "bot_data")
        
        # We open the bot's private browser again
        context = await p.chromium.launch_persistent_context(
            user_data_dir,
            headless=False, # We want to watch it happen
            channel="chrome"
        )
        
        page = context.pages[0]
        
        # Go directly to your feed
        print("Navigating to LinkedIn...")
        await page.goto("https://www.linkedin.com/feed/")
        
        # Wait a few seconds to see if it's the login page or the feed
        await asyncio.sleep(5) 
        
        title = await page.title()
        if "Feed" in title or "LinkedIn" in title:
            print(f"SUCCESS! You are logged in. Page Title: {title}")
        else:
            print("FAILURE: It looks like you're back at the login screen.")

        await context.close()

asyncio.run(run())