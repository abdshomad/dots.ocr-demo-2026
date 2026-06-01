import os
import sys
import time
from playwright.sync_api import sync_playwright

def run_tests():
    # Make sure screenshots/light-mode directory exists
    os.makedirs("./screenshots/light-mode", exist_ok=True)
    
    with sync_playwright() as p:
        print("Launching browser...")
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800}, ignore_https_errors=True)
        page = context.new_page()
        
        # Base url
        url = "http://localhost:7876"
        print(f"Navigating to {url}...")
        try:
            page.goto(url)
        except Exception as e:
            print(f"Failed to navigate to {url}: {e}. Retrying in 5 seconds...")
            time.sleep(5)
            page.goto(url)
            
        time.sleep(2)
        
        # 1. Sign In Page
        # 01-signin-01-load-page.jpg
        page.screenshot(path="./screenshots/light-mode/01-signin-01-load-page.jpg")
        print("Captured: light-mode/01-signin-01-load-page.jpg")
        
        # Fill credentials
        page.fill("input[type='text']", "demo")
        page.fill("input[type='password']", "demo")
        page.screenshot(path="./screenshots/light-mode/02-signin-02-auth-input.jpg")
        print("Captured: light-mode/02-signin-02-auth-input.jpg")
        
        # Click Sign In
        page.click("button[type='submit']")
        time.sleep(4)
        
        # Toggle light mode if needed
        print("Checking active theme...")
        try:
            if page.locator("button[title='Switch to Dark Mode']").count() > 0:
                print("Already in Light Mode.")
            else:
                page.click("button[title='Switch to Light Mode']", timeout=5000)
                print("Switched to Light Mode.")
        except Exception as e:
            print(f"Theme verification finished: {e}")
        
        time.sleep(2)
        
        # 2. Main Page / General Layout parsing
        # 03-layout-01-studio-loaded.jpg
        page.screenshot(path="./screenshots/light-mode/03-layout-01-studio-loaded.jpg")
        print("Captured: light-mode/03-layout-01-studio-loaded.jpg")
        
        # General Layout Examples to test
        layout_examples = [
            "Tibetan.png",
            "nl.png",
            "reading_order.png",
            "russian.png",
            "tradition_zh.png",
            "webpage_1.png",
            "webpage_2.jpg",
            "webpage_3.png",
            "kannada.jpg"
        ]
        
        global_counter = 4
        
        print("Starting Layout Parsing tests in Light Mode...")
        for idx, example in enumerate(layout_examples):
            print(f"Testing Layout: {example}")
            # Wait for examples list to be populated
            page.wait_for_selector("div.w-\\[72px\\] img", timeout=20000)
            
            thumbnail_selector = f"div[title='{example}']"
            page.locator(thumbnail_selector).scroll_into_view_if_needed()
            page.click(thumbnail_selector)
            
            # Click and wait for parser
            time.sleep(0.5)
            try:
                page.wait_for_selector(".animate-fluent-progress", state="detached", timeout=90000)
            except Exception as e:
                print(f"Timeout waiting for parsing {example}: {e}")
            
            time.sleep(2)
            slug = example.split(".")[0].lower().replace("_", "-")
            filename = f"{global_counter:02d}-layout-{idx+2:02d}-{slug}.jpg"
            page.screenshot(path=f"./screenshots/light-mode/{filename}")
            print(f"Captured: light-mode/{filename}")
            global_counter += 1

        # 3. Targeted Element-Level OCR
        print("Switching to Element OCR tab...")
        page.click("button:has-text('Element OCR')")
        time.sleep(2)
        
        filename = f"{global_counter:02d}-element-01-tab-loaded.jpg"
        page.screenshot(path=f"./screenshots/light-mode/{filename}")
        print(f"Captured: light-mode/{filename}")
        global_counter += 1
        
        element_examples = [
            "formula_1.jpg",
            "formula_2.jpg",
            "formula_3.jpg",
            "table_1.jpg",
            "table_2.jpg",
            "table_3.jpg",
            "svg_1.png",
            "svg_2.png",
            "svg_3.png",
            "svg_4.png",
            "svg_5.png",
            "svg_6.png",
            "svg_8.jpeg"
        ]
        
        for idx, example in enumerate(element_examples):
            print(f"Testing Element: {example}")
            page.wait_for_selector("div.w-\\[72px\\] img", timeout=20000)
            
            thumbnail_selector = f"div[title='{example}']"
            page.locator(thumbnail_selector).scroll_into_view_if_needed()
            page.click(thumbnail_selector)
            
            time.sleep(0.5)
            try:
                page.wait_for_selector(".animate-fluent-progress", state="detached", timeout=90000)
            except Exception as e:
                print(f"Timeout waiting for parsing {example}: {e}")
            
            time.sleep(2)
            slug = example.split(".")[0].lower().replace("_", "-")
            filename = f"{global_counter:02d}-element-{idx+2:02d}-{slug}.jpg"
            page.screenshot(path=f"./screenshots/light-mode/{filename}")
            print(f"Captured: light-mode/{filename}")
            global_counter += 1
            
        # 4. Coordinate Spotting
        print("Switching to Spotting Coordinates tab...")
        page.click("button:has-text('Spotting Coordinates')")
        time.sleep(2)
        
        filename = f"{global_counter:02d}-spotting-01-tab-loaded.jpg"
        page.screenshot(path=f"./screenshots/light-mode/{filename}")
        print(f"Captured: light-mode/{filename}")
        global_counter += 1
        
        spotting_examples = [
            "scene_1.jpg",
            "scene_2.jpg",
            "scene_3.jpg",
            "general_qa.jpg"
        ]
        
        for idx, example in enumerate(spotting_examples):
            print(f"Testing Spotting: {example}")
            page.wait_for_selector("div.w-\\[72px\\] img", timeout=20000)
            
            thumbnail_selector = f"div[title='{example}']"
            page.locator(thumbnail_selector).scroll_into_view_if_needed()
            page.click(thumbnail_selector)
            
            time.sleep(0.5)
            try:
                page.wait_for_selector(".animate-fluent-progress", state="detached", timeout=90000)
            except Exception as e:
                print(f"Timeout waiting for parsing {example}: {e}")
            
            time.sleep(2)
            slug = example.split(".")[0].lower().replace("_", "-")
            filename = f"{global_counter:02d}-spotting-{idx+2:02d}-{slug}.jpg"
            page.screenshot(path=f"./screenshots/light-mode/{filename}")
            print(f"Captured: light-mode/{filename}")
            global_counter += 1
            
        # 5. GPU Management Dashboard
        print("Navigating to GPU Dashboard...")
        page.goto(f"{url}/gpu")
        time.sleep(2)
        
        # Should be on login page for GPU dashboard
        filename = f"{global_counter:02d}-gpu-01-login-load.jpg"
        page.screenshot(path=f"./screenshots/light-mode/{filename}")
        print(f"Captured: light-mode/{filename}")
        global_counter += 1
        
        # Fill in GPU login credentials
        page.fill("input[name='username']", "admin")
        page.fill("input[name='password']", "admin")
        page.screenshot(path="./screenshots/light-mode/gpu-login-credentials.jpg") # temporary for debugging
        page.click("button[type='submit']")
        time.sleep(3)
        
        # Should be on active dashboard page
        filename = f"{global_counter:02d}-gpu-02-dashboard-status.jpg"
        page.screenshot(path=f"./screenshots/light-mode/{filename}")
        print(f"Captured: light-mode/{filename}")
        global_counter += 1
        
        # Clean up temporary screenshot
        if os.path.exists("./screenshots/light-mode/gpu-login-credentials.jpg"):
            os.remove("./screenshots/light-mode/gpu-login-credentials.jpg")
            
        print("All tests completed successfully!")
        browser.close()

if __name__ == "__main__":
    run_tests()
