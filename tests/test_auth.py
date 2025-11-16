import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from app import db
from app.models import User
import threading
import time
from app import create_app
from run import app


# --- Fixture 1: The Server (Module Scope) ---
@pytest.fixture(scope="module")
def live_server():
    """
    Starts the Flask app in a background thread.
    This runs ONCE for the whole test file.
    """
    app = create_app()
    port = 5001

    def run_server():
        app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)

    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()

    time.sleep(2)  # Give the server a moment to start

    base_url = f"http://127.0.0.1:{port}"
    yield base_url
    # Server thread will die automatically (daemon)

# --- Fixture 2: The Driver (Function Scope) ---
@pytest.fixture(scope="function")
def driver_setup(live_server):
    """
    Sets up a new, clean Safari driver for EACH test function.
    It depends on the 'live_server' fixture.
    """
    # Get the base_url from the live_server fixture
    base_url = live_server

    # --- 2. Set up Selenium Driver ---
    driver = webdriver.Safari()
    driver.implicitly_wait(3)

    # --- 3. Yield Driver and Base URL to Test ---
    yield driver, base_url

    # --- 4. Teardown (runs after EACH test) ---
    driver.quit()

def test_admin_login_success(driver_setup):
    """
    Test Case (POSITIVE): Successful Admin Login
    Goal: Verify that a user with correct admin credentials can log in
    and is redirected to the admin dashboard.
    """
    driver, base_url = driver_setup

    # 1. Go to the login page
    driver.get(f"{base_url}/login")

    # 2. Fill the form
    driver.find_element(By.NAME, "email").send_keys("admin@app.com")
    driver.find_element(By.NAME, "password").send_keys("password123")

    # 3. Act
    driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
    time.sleep(1)

    # 4. Assert
    assert "/admin" in driver.current_url
    page_source = driver.page_source
    assert "Панель Адміністратора" in page_source
    assert "Вітаємо, Адмін" in page_source

def test_login_fail_wrong_password(driver_setup):
    """
    Test Case (NEGATIVE): Failed Login (Wrong Password)
    Goal: Verify that a user with a valid email but an incorrect password
    is denied access, remains on the login page, and is shown an error message.
    """
    driver, base_url = driver_setup

    # 1. Go to the login page
    driver.get(f"{base_url}/login")

    # 2. Find elements and fill with bad data
    driver.find_element(By.NAME, "email").send_keys("admin@app.com")
    driver.find_element(By.NAME, "password").send_keys("wrongpassword")

    # 3. Find and click the submit button
    driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
    time.sleep(1)

    # 4. Assert
    assert "/login" in driver.current_url
    page_source = driver.page_source
    assert "Вхід не вдався. Будь ласка, перевірте email та пароль." in page_source
    assert "Панель Адміністратора" not in page_source

def test_client_login_success(driver_setup):
    """
    Test Case (POSITIVE): Successful Client Login.
    Goal: Verify that a user with correct client credentials can log in,
    is redirected to the home page, and sees a success flash message.
    """
    driver, base_url = driver_setup

    # 1. Go to the login page
    driver.get(f"{base_url}/login")

    # 2. Find elements and fill the form
    driver.find_element(By.NAME, "email").send_keys("client@app.com")
    driver.find_element(By.NAME, "password").send_keys("password123")

    # 3. Find and click the submit button
    driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
    time.sleep(1)

    # 4. Assert
    assert driver.current_url == f"{base_url}/"
    page_source = driver.page_source
    assert "Ви успішно увійшли." in page_source
    assert "Моє Обране" in page_source
    assert "Адмінка" not in page_source

def test_registration_success(driver_setup):
    """
    Test Case (POSITIVE): Successful New User Registration.
    Goal: Verify that a new user can register with a unique email,
    is redirected to the login page, and sees a success message.
    """
    driver, base_url = driver_setup

    # Generate a unique email using the current time
    # This ensures the test passes every time (no "email already exists" error)
    unique_email = f"testuser_{int(time.time())}@example.com"

    try:
        # 1. Go to the registration page
        driver.get(f"{base_url}/register")

        # 2. Fill the registration form
        driver.find_element(By.NAME, "first_name").send_keys("Test")
        driver.find_element(By.NAME, "last_name").send_keys("User")
        driver.find_element(By.NAME, "email").send_keys(unique_email)
        driver.find_element(By.NAME, "phone").send_keys("+380123456789")
        driver.find_element(By.NAME, "password").send_keys("pass1234")
        driver.find_element(By.NAME, "confirm_password").send_keys("pass1234")

        # 3. Click the submit button
        driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()

        time.sleep(1)  # Wait for redirect

        # 4. Assert (Verify the results)
        # Check 1: Were we redirected to the login page?
        assert "/login" in driver.current_url

        # Check 2: Did the success flash message appear?
        page_source = driver.page_source
        assert "Ваш акаунт успішно створено! Тепер ви можете увійти." in page_source
    finally:
        # --- Cleanup ---
        # This code will run EVEN IF the 'assert' fails.
        print(f"CLEANUP: Trying to delete user {unique_email}...")

        with app.app_context():
            # Find the user we just created
            user_to_delete = User.query.filter_by(email=unique_email).first()

            if user_to_delete:
                db.session.delete(user_to_delete)
                db.session.commit()
                print(f"CLEANUP: User {unique_email} successfully deleted.")
            else:
                # This will happen if the test failed before the user was created
                print(f"CLEANUP: User {unique_email} not found in DB (test may have failed).")

def test_client_cannot_access_admin(driver_setup):
    """
    Test Case (NEGATIVE): Client cannot access admin dashboard.
    Goal: Verify that a non-admin user (client) is silently redirected
    to the home page when trying to access the /admin URL.
    """
    driver, base_url = driver_setup

    client_email = "client@app.com"
    client_password = "password123"

    # --- 1. Act (Login as Client) ---
    driver.get(f"{base_url}/login")
    driver.find_element(By.NAME, "email").send_keys(client_email)
    driver.find_element(By.NAME, "password").send_keys(client_password)
    driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
    time.sleep(1)  # Wait for login
    print("STEP 1: Logged in as client successfully.")

    # --- 2. Act (Attempt to access /admin) ---
    admin_url = f"{base_url}/admin"
    driver.get(admin_url)
    time.sleep(1)  # Wait for redirect to happen
    print(f"STEP 2: Attempted to access {admin_url}. Current URL: {driver.current_url}")

    # --- 3. Assert (Verification) ---

    # Assert 1: We are NOT on the admin page.
    # This is the most important check.
    assert "/admin" not in driver.current_url
    print("ASSERTION PASSED: Current URL is not /admin.")

    # Assert 2: The page content does not contain the admin title.
    page_source = driver.page_source
    assert "Панель Адміністратора" not in page_source
    print("ASSERTION PASSED: Page does not contain admin title.")

def test_guest_cannot_access_favorites(driver_setup):
    """
    Test Case (NEGATIVE): Guest (unauthenticated user) cannot access favorites.
    Goal: Verify that an unauthenticated user is redirected to the
    login page when trying to access /my-favorites.
    """
    driver, base_url = driver_setup

    # --- 1. Act  ---
    favorites_url = f"{base_url}/my-favorites"
    driver.get(favorites_url)
    time.sleep(1)

    current_url = driver.current_url
    print(f"STEP 1: Attempted to access {favorites_url}. Current URL: {current_url}")

    # --- 2. Assert ---

    # Assert 1: We were redirected to the login page.
    # The URL should now contain '/login'
    assert "/login" in current_url
    print("ASSERTION PASSED: User was correctly redirected to the login page.")

    # Assert 2: (Optional but good) The page content shows the login form.
    page_source = driver.page_source
    assert "Увійти" in page_source
    print("ASSERTION PASSED: Login page content is visible.")