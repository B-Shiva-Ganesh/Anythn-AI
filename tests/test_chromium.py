import asyncio
from playwright.async_api import async_playwright

async def test():
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-blink-features=AutomationControlled"]
        )
        page = await browser.new_page()
        resp = await page.goto("https://example.com", wait_until="domcontentloaded", timeout=15000)
        title = await page.title()
        print("Chromium SUCCESS! Status:", resp.status if resp else "None", "Title:", title)
        await browser.close()

asyncio.run(test())
