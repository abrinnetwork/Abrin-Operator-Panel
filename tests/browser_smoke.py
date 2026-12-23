"""Run against the LOCAL demo only. Never point this script at a real PBX."""
import asyncio
import os
from pathlib import Path
from playwright.async_api import async_playwright


async def main():
    output=Path(os.getenv("ABRIN_SCREENSHOTS","test-results"))
    output.mkdir(exist_ok=True,parents=True)
    async with async_playwright() as playwright:
        launch={}
        if os.getenv("ABRIN_CHROMIUM"):
            launch["executable_path"]=os.environ["ABRIN_CHROMIUM"]
        browser=await playwright.chromium.launch(**launch)
        page=await browser.new_page(viewport={"width":1536,"height":1100},device_scale_factor=1)
        errors=[]
        page.on("pageerror",lambda error:errors.append(str(error)))
        page.on("console",lambda message:errors.append(message.text) if message.type=="error" else None)
        await page.goto("http://127.0.0.1:8088")
        await page.wait_for_function("document.fonts.status === 'loaded'")
        await page.screenshot(path=str(output/"login.png"),full_page=True)
        await page.locator("#demo-login").click()
        await page.locator(".extension-card").first.wait_for()
        assert await page.locator(".extension-card").count()==16
        await page.screenshot(path=str(output/"dashboard.png"),full_page=True)
        await page.locator("#extension-search").fill("۲۰۳")
        assert await page.locator(".extension-card").count()==1
        await page.locator('[data-favorite="203"]').click()
        await page.locator("#extension-search").fill("")
        await page.locator('[data-state="favorite"]').click()
        assert await page.locator(".extension-card").count()==1
        await page.locator('[data-open="203"]').click()
        assert await page.locator("#dial-confirm").is_disabled()
        await page.keyboard.press("Escape")
        await page.locator('[data-state="all"]').click()
        await page.locator('#state-filters [data-state="busy"]').click()
        assert await page.locator(".extension-card").count()==3
        await page.locator('[data-state="all"]').click()
        await page.locator('nav [data-view="queues"]').click()
        assert await page.locator(".queue-detail").count()==2
        await page.locator('nav [data-view="board"]').click()
        await page.locator("#theme-button").click()
        await page.screenshot(path=str(output/"dashboard-dark.png"),full_page=True)
        await page.locator("#theme-button").click()
        await page.locator("#settings-button").click()
        await page.locator("#compact-input").check()
        assert await page.locator("body.compact").count()==1
        await page.locator("#compact-input").uncheck()
        await page.keyboard.press("Escape")
        await page.set_viewport_size({"width":390,"height":844})
        assert await page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        await page.screenshot(path=str(output/"dashboard-mobile.png"),full_page=True)
        await page.locator("#menu-toggle").click()
        await page.locator('nav [data-view="calls"]').click()
        assert await page.locator("#calls-view").is_visible()
        await page.locator("#account-button").click()
        async with page.expect_response(lambda r: r.url.endswith('/api/logout') and r.request.method=='POST') as logout_response:
            await page.locator("#logout-button").click()
        assert (await logout_response.value).status==200
        await page.locator("#login-view").wait_for(state="visible")
        assert await page.locator("#login-view").is_visible()
        assert not errors,errors
        await browser.close()
        print("Browser smoke passed: login, demo, filters, favorites, read-only controls, queues, dark mode, settings, mobile layout and logout.")


if __name__=="__main__":
    asyncio.run(main())
