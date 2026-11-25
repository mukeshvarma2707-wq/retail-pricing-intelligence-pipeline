from playwright.sync_api import sync_playwright

url = "https://www.croma.com/apple-iphone-17-pro-max-256gb-silver-/p/317432"

with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=True,
        args=["--disable-blink-features=AutomationControlled"]
    )
    context = browser.new_context(
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        viewport={"width": 1366, "height": 768},
        locale="en-IN",
    )
    # Hide webdriver flag from Akamai
    context.add_init_script(
        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    )
    page = context.new_page()
    page.goto(url, wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(3000)

    print("Page Title:", page.title())
    body_text = page.locator("body").inner_text()
    print("First 600 chars of visible text:\n", body_text[:600])
    browser.close()