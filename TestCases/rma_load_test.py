# rma_reload_test.py
# 🧪 Selenium E2E Test: RMA Dashboard Reload Stability
# Steps:
#   1. Open / reload 3x
#   2. Login (admin/admin)
#   3. Dashboard → reload 3x
#   4. View report → reload 3x
#   5. Back → reload 3x
#   6. Logout → reload 3x

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time


def reload_page(driver, count=3, wait_time=2):
    """Reload the current page N times."""
    for i in range(count):
        print(f"🔁 Reloading ({i+1}/{count}) → {driver.current_url}")
        driver.refresh()
        time.sleep(wait_time)


# === SETUP ===
driver = webdriver.Chrome()  # or webdriver.Firefox()
driver.maximize_window()
wait = WebDriverWait(driver, 10)

try:
    # === STEP 1: Visit main page ===
    driver.get("http://localhost:5173/")
    wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    print("✅ Reached Home Page.")
    reload_page(driver)

    # === STEP 2: Login ===
    print("🔐 Attempting Login...")
    username = wait.until(EC.presence_of_element_located((By.NAME, "username")))
    password = driver.find_element(By.NAME, "password")
    username.clear()
    password.clear()
    username.send_keys("admin")
    password.send_keys("admin")

    login_btn = driver.find_element(By.CSS_SELECTOR, "button[type='submit'], button.btn-primary")
    login_btn.click()

    # Wait for dashboard redirect
    wait.until(EC.url_contains("/dashboard"))
    print("✅ Login successful. Now on Dashboard:", driver.current_url)
    reload_page(driver)

    # === STEP 3: Click “View” (opens report page) ===
    print("🔍 Opening report...")
    view_btn = wait.until(
        EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'View') or contains(.,'🔍')]"))
    )
    view_btn.click()

    wait.until(EC.url_contains("/report/"))
    print("✅ Report page opened:", driver.current_url)
    reload_page(driver)

    # === STEP 4: Back button to dashboard ===
    print("⬅️ Returning to Dashboard...")
    back_btn = wait.until(
        EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'Back') or contains(.,'←')]"))
    )
    back_btn.click()

    wait.until(EC.url_contains("/dashboard"))
    print("✅ Back to Dashboard:", driver.current_url)
    reload_page(driver)

    # === STEP 5: Logout ===
    print("🚪 Logging out...")
    logout_btn = wait.until(
        EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'Logout') or contains(.,'🚪')]"))
    )
    logout_btn.click()

    wait.until(EC.url_contains("/auth/login"))
    print("✅ Logged out successfully. Now at:", driver.current_url)
    reload_page(driver)

    print("\n🎉 TEST COMPLETED SUCCESSFULLY!")

except Exception as e:
    print(f"❌ TEST FAILED: {e}")

finally:
    time.sleep(3)
    driver.quit()
