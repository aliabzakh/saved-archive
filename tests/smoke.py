"""Smoke test. Run server.py first. Needs: pip install playwright && playwright install chromium"""
import asyncio,os
os.makedirs('tests/shots',exist_ok=True)
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(); pg=await b.new_page(viewport={'width':1360,'height':850})
        er=[]; pg.on('pageerror',lambda e:er.append(str(e))); 
        await pg.goto(f"http://127.0.0.1:{os.environ.get('PORT',8123)}/index.html",wait_until='domcontentloaded'); await pg.wait_for_selector('#res .it',timeout=30000); await pg.wait_for_timeout(600)
        await pg.screenshot(path='tests/shots/s1.png')
        await pg.evaluate("location.hash='recipes'"); await pg.wait_for_timeout(300); await pg.click('#res .it'); await pg.wait_for_timeout(200); await pg.screenshot(path='tests/shots/s2.png'); await pg.click('#x')
        for q in ['chocolate cake','beach','design','music']:
            await pg.fill('#q',q); await pg.press('#q','Enter'); await pg.wait_for_timeout(350); print(q,await pg.inner_text('#cnt'),(await pg.locator('#res .it b').all_inner_texts())[:4])
        await pg.fill('#q',''); await pg.evaluate("location.hash='watch-read'"); await pg.wait_for_timeout(400); await pg.screenshot(path='tests/shots/s3.png')
        await pg.evaluate("location.hash='practical'"); await pg.wait_for_timeout(300); print(await pg.inner_text('#cnt'))
        await pg.evaluate("location.hash='suggest'"); await pg.wait_for_timeout(300); await pg.click('[data-m]'); await pg.wait_for_function("!document.querySelector('#ask').disabled",timeout=90000); print(await pg.inner_text('#say'),await pg.locator('#res .it b').all_inner_texts())
        await pg.set_viewport_size({'width':390,'height':800}); await pg.evaluate("location.hash='places'"); await pg.wait_for_timeout(500); await pg.screenshot(path='tests/shots/s4.png'); print('w',await pg.evaluate('document.documentElement.scrollWidth'))
        print('errors',er); await b.close()
asyncio.run(main())
