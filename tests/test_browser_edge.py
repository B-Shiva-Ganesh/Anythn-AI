import asyncio
from playwright.async_api import async_playwright

async def test():
    async with async_playwright() as p:
        try:
            browser = await p.chromium.launch(
                channel="msedge",
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                    "--disable-extensions",
                    "--no-first-run",
                    "--no-default-browser-check"
                ]
            )
            page = await browser.new_page()
            # Test with wait_until='commit' or 'domcontentloaded'
            resp = await page.goto("https://example.com", wait_until="commit", timeout=15000)
            await page.wait_for_load_state("domcontentloaded", timeout=10000)
            print("Edge commit SUCCESS! Status:", resp.status if resp else "None", "Title:", await page.title())
            content = await page.inner_text("body")
            print("Body snippet:", content[:100].strip())
            await browser.close()
        except Exception as e:
            print("Edge test error:", type(e), e)

asyncio.run(test())
