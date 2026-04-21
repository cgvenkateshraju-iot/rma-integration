import json
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options

# === Load Router Credentials from JSON ===
with open("cred_dump/router_info.json") as f:
    creds = json.load(f)

ip = creds["IP_Address"]
print(f"\n🌐 Starting scrape for router: {ip}")

# === Configure Selenium for Chromium ===
options = Options()
# options.binary_location = "/usr/bin/chromium-browser"  # Adjust if needed
# options.add_argument("--headless=new")  # Uncomment to run headless
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")

service = Service("/usr/bin/chromedriver")  
# Use system or snap chromedriver
# service = Service("/usr/lib/chromium-browser/chromedriver")  # Adjust path if needed

try:
    driver = webdriver.Chrome(service=service, options=options)

    # === Step 1: Login to Router Admin Panel ===
    driver.get(f"http://{ip}")
    time.sleep(2)

    # Fill login form
    driver.find_element(By.XPATH, "//input[@type='text' or @name='username']").send_keys(creds["User"])
    driver.find_element(By.XPATH, "//input[@type='password']").send_keys(creds["Password"])
    driver.find_element(By.XPATH, "//button[text()='Login']").click()
    time.sleep(4)

    # Dismiss any popup alert (optional)
    try:
        driver.find_element(By.XPATH, "//button[contains(text(), 'OK')]").click()
        time.sleep(1)
    except:
        pass

    # === Step 2: Scrape Dashboard Tabs ===
    tabs = [
        ("Home", "/#/dashboard"),
        ("Connection", "/#/html/status/status_connection.html"),
        ("Devices", "/#/html/status/status_devicetable.html"),
        ("Internet", "/#/html/status/status_internetstatus_ipv6.html"),
        ("Ethernet", "/#/html/status/status_lanstatus_ipv6.html"),
        ("Wi-Fi", "/#/html/status/status_wirelessstatus.html")
    ]

    scraped_data = {}
    for name, path in tabs:
        try:
            driver.get(f"http://{ip}{path}")
            time.sleep(3)
            body_text = driver.find_element(By.TAG_NAME, "body").text
            scraped_data[name] = body_text
        except Exception as e:
            scraped_data[name] = f"Error: {str(e)}"

    # === Step 3: Scrape RMA Test Page ===
    try:
        rma_url = f"https://{ip}/rma.html"
        driver.get(rma_url)
        time.sleep(2)

        # Click the "Run" button
        run_btn = driver.find_element(By.XPATH, "//input[@value='Run']")
        run_btn.click()

        print("⏳ Waiting for test results...")
        time.sleep(7)  # Allow time for test to complete

        # Extract module statuses
        module_status = {}
        labels = driver.find_elements(By.XPATH, "//label[contains(., 'Pass') or contains(., 'Fail')]")
        for label in labels:
            try:
                module = label.text.split()[0].strip()
                status = label.text.split()[1].strip()
                module_status[module] = status
            except:
                continue

        # Extract test result content
        test_output = driver.find_element(By.XPATH, "//textarea").get_attribute("value")

        # Save to scraped_data
        scraped_data["RMA_Test_Modules"] = module_status
        scraped_data["RMA_Test_Results"] = test_output

        print("✅ RMA test data scraped.")

    except Exception as e:
        scraped_data["RMA_Error"] = f"Failed to scrape RMA page: {e}"

    # === Step 4: Save Output to JSON ===
    out_path = f"cred_dump/{ip.replace('.', '_')}_dashboard.json"
    with open(out_path, "w") as f:
        json.dump(scraped_data, f, indent=2)

    print(f"✅ Scraped router data saved to '{out_path}'")

except Exception as e:
    print(f"❌ Error scraping {ip}: {e}")

finally:
    try:
        driver.quit()
    except PermissionError:
        print("⚠️ Could not terminate ChromeDriver due to Snap sandbox restrictions.")
    except Exception:
        pass
