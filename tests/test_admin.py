import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
import threading
import time
from app import create_app, db
from app.models import Car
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


def test_admin_toggle_stock_status(driver_setup):
    """
    Test Case (POSITIVE): Admin toggles a car's stock status.
    Goal: Verify admin can create a car as 'Out of Stock',
    edit it to 'In Stock', and verify the change on the dashboard.
    """
    driver, base_url = driver_setup

    # --- Unique data for this test ---
    test_model_name = f"StockToggleCar {int(time.time())}"
    test_car_id = None

    try:
        # --- 1. Arrange ---
        print(f"SETUP: Creating car {test_model_name} with in_stock=False...")
        with app.app_context():
            new_car = Car(
                make="TestMake",
                model=test_model_name,
                year=2021,
                price=5000,
                mileage=50,
                description="Testing stock status toggle",
                in_stock=False  # <-- CRITICAL SETUP: Start as 'False'
            )
            db.session.add(new_car)
            db.session.commit()
            test_car_id = new_car.id
            print(f"SETUP: Car created with ID: {test_car_id}")

        assert test_car_id is not None

        # --- 2. Act ---
        driver.get(f"{base_url}/login")
        driver.find_element(By.NAME, "email").send_keys("admin@app.com")
        driver.find_element(By.NAME, "password").send_keys("password123")
        driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
        time.sleep(1)

        driver.get(f"{base_url}/admin/car/edit/{test_car_id}")
        time.sleep(1)
        assert f"/admin/car/edit/{test_car_id}" in driver.current_url

        in_stock_checkbox = driver.find_element(By.NAME, "in_stock")

        # Verify initial state is "Not Checked"
        assert not in_stock_checkbox.is_selected()
        print("ASSERTION PASSED: Checkbox is initially un-checked.")

        # Click the checkbox to mark it as "True"
        in_stock_checkbox.click()

        # Save the change
        driver.find_element(By.NAME, "submit_text").click()
        time.sleep(1)  # Wait for page to reload

        # --- 3. Assert ---
        assert "Текстові дані автомобіля оновлено!" in driver.page_source

        updated_checkbox = driver.find_element(By.NAME, "in_stock")
        assert updated_checkbox.is_selected()
        print("ASSERTION PASSED: Checkbox is now selected on edit page.")

        driver.find_element(By.LINK_TEXT, "Адмінка").click()
        time.sleep(1)

        assert "/admin" in driver.current_url

        # Dynamic XPath to find the status for our specific car
        # (finds the row containing our model name, then gets the 4th cell)
        status_xpath = f"//tr[contains(., '{test_model_name}')]/td[4]"
        status_text_raw = driver.find_element(By.XPATH, status_xpath).text

        # Clean the text (e.g. from " Так " to "Так")
        status_text_clean = status_text_raw.strip()

        assert status_text_clean == "Так"
        print("ASSERTION PASSED: Stock status updated to 'Так' on dashboard.")

    finally:
        # --- 4. Cleanup ---
        if test_car_id:
            print(f"CLEANUP: Trying to delete car ID {test_car_id}...")
            with app.app_context():
                car_to_delete = db.session.get(Car, test_car_id)
                if car_to_delete:
                    db.session.delete(car_to_delete)
                    db.session.commit()
                    print(f"CLEANUP: Car ID {test_car_id} successfully deleted.")
                else:
                    print(f"CLEANUP: Car ID {test_car_id} was not found (already deleted, or test failed early).")

def test_admin_create_car(driver_setup):
    """
    Test Case (POSITIVE): Admin creates a new car.
    Goal: Verify admin can log in, fill the 'add car' form,
    and successfully create a new car, landing on the edit page.
    """
    driver, base_url = driver_setup

    test_make = "Test Make"
    test_model = f"Test Model {int(time.time())}"

    try:
        # --- 1. Arrange ---
        driver.get(f"{base_url}/login")
        driver.find_element(By.NAME, "email").send_keys("admin@app.com")
        driver.find_element(By.NAME, "password").send_keys("password123")
        driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
        time.sleep(1)

        # --- 2. Act ---
        driver.get(f"{base_url}/admin/car/add")
        time.sleep(1)

        driver.find_element(By.NAME, "make").send_keys(test_make)
        driver.find_element(By.NAME, "model").send_keys(test_model)
        driver.find_element(By.NAME, "year").send_keys("2025")
        driver.find_element(By.NAME, "price").send_keys("99999")
        driver.find_element(By.NAME, "mileage").send_keys("10")
        driver.find_element(By.NAME, "description").send_keys("Test Description")
        driver.find_element(By.NAME, "submit_text").click()
        time.sleep(1)

        # --- 3. Assert  ---
        assert "/admin/car/edit/" in driver.current_url
        page_source = driver.page_source
        assert f"Автомобіль {test_make} {test_model} створено" in page_source
        print(f"ASSERTION PASSED: Car {test_model} created.")

    finally:
        # --- 4. Cleanup ---
        print(f"CLEANUP: Trying to delete car {test_model}...")

        with app.app_context():
            car_to_delete = Car.query.filter_by(model=test_model).first()
            if car_to_delete:
                db.session.delete(car_to_delete)
                db.session.commit()
                print(f"CLEANUP: Car {test_model} successfully deleted.")
            else:
                print(f"CLEANUP: Car {test_model} not found in DB.")

def test_admin_update_car(driver_setup):
    """
    Test Case (POSITIVE): Admin updates an existing car.
    Goal: Verify admin can edit a dynamically created car's text fields
    (price, description) and the changes persist after saving.
    """
    driver, base_url = driver_setup

    original_model = f"UpdateTestCar {int(time.time())}"
    original_price = "50000"

    new_price = "55555"
    new_description = "This is the updated description."

    # We don't know the ID until we create the car
    test_car_id = None

    try:
        # --- 1. Arrange ---
        print(f"SETUP: Creating car {original_model} in DB...")

        with app.app_context():
            new_car = Car(
                make="TestMake",
                model=original_model,
                year=2020,
                price=original_price,
                mileage=100,
                description="Original description"
            )
            db.session.add(new_car)
            db.session.commit()

            # The most crucial step: get the ID of the created car
            test_car_id = new_car.id
            print(f"SETUP: Car created with ID: {test_car_id}")

        # If we didn't get an ID, the test can't continue
        assert test_car_id is not None

        # --- 2. Act ---
        driver.get(f"{base_url}/login")
        driver.find_element(By.NAME, "email").send_keys("admin@app.com")
        driver.find_element(By.NAME, "password").send_keys("password123")
        driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
        time.sleep(1)

        # Go directly to the edit page for this new car
        driver.get(f"{base_url}/admin/car/edit/{test_car_id}")
        time.sleep(1)

        # Verify we are on the correct page
        assert f"/admin/car/edit/{test_car_id}" in driver.current_url

        # Find the fields and clear them
        price_field = driver.find_element(By.NAME, "price")
        desc_field = driver.find_element(By.NAME, "description")

        price_field.clear()
        desc_field.clear()

        # Enter the new data
        price_field.send_keys(new_price)
        desc_field.send_keys(new_description)

        # Save the changes
        driver.find_element(By.NAME, "submit_text").click()
        time.sleep(1)  # Wait for reload

        # --- 3. Assert ---
        # We should still be on the same edit page
        assert f"/admin/car/edit/{test_car_id}" in driver.current_url

        # Check for the flash message
        page_source = driver.page_source
        assert "Текстові дані автомобіля оновлено!" in page_source

        # Check that the values in the fields persisted (most important!)
        assert float(driver.find_element(By.NAME, "price").get_attribute("value")) == float(new_price)
        assert driver.find_element(By.NAME, "description").get_attribute("value") == new_description

        print(f"ASSERTION PASSED: Car {original_model} (ID: {test_car_id}) updated.")

    finally:
        # --- 4. Cleanup ---
        if test_car_id:
            print(f"CLEANUP: Trying to delete car ID {test_car_id}...")
            with app.app_context():
                # Use db.session.get() to find by Primary Key
                car_to_delete = db.session.get(Car, test_car_id)
                if car_to_delete:
                    db.session.delete(car_to_delete)
                    db.session.commit()
                    print(f"CLEANUP: Car ID {test_car_id} successfully deleted.")
                else:
                    print(f"CLEANUP: Car ID {test_car_id} not found in DB.")

def test_admin_delete_car(driver_setup):
    """
    Test Case (POSITIVE): Admin deletes an existing car.
    Goal: Verify admin can delete a dynamically created car from the dashboard,
    accept the confirmation alert, and see the car removed from the list.
    """
    driver, base_url = driver_setup

    test_model_name = f"DeleteTestCar {int(time.time())}"
    test_car_id = None

    try:
        # --- 1. Arrange ---
        print(f"SETUP: Creating car {test_model_name} in DB...")
        with app.app_context():
            new_car = Car(
                make="ToDelete",
                model=test_model_name,
                year=2000,
                price=1000,
                mileage=100,
                description="This car will be deleted"
            )
            db.session.add(new_car)
            db.session.commit()
            test_car_id = new_car.id
            print(f"SETUP: Car created with ID: {test_car_id}")

        assert test_car_id is not None

        # --- 2. Act ---
        driver.get(f"{base_url}/login")
        driver.find_element(By.NAME, "email").send_keys("admin@app.com")
        driver.find_element(By.NAME, "password").send_keys("password123")
        driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
        time.sleep(1)

        # Go to the admin dashboard
        driver.get(f"{base_url}/admin")
        time.sleep(1)

        delete_button = driver.find_element(
            By.XPATH,
            f"//form[contains(@action, '/admin/car/delete/{test_car_id}')]/button[@type='submit']"
        )
        delete_button.click()

        # --- Handle the confirmation alert ---
        # The HTML "onclick='return confirm...'" confirms this is needed.
        time.sleep(1)  # Wait for alert to appear
        alert = driver.switch_to.alert
        alert.accept()

        # Wait for page to process deletion and reload
        time.sleep(1)

        # --- 3. Assert ---
        # Check we are still on the admin page
        assert "/admin" in driver.current_url

        page_source = driver.page_source
        assert "Автомобіль видалено." in page_source

        # Check that the car model is no longer on the page
        assert test_model_name not in page_source
        print(f"ASSERTION PASSED: Car {test_model_name} (ID: {test_car_id}) deleted from UI.")

    finally:
        # --- 4. Cleanup ---
        if test_car_id:
            print(f"CLEANUP: Verifying car ID {test_car_id} is deleted...")
            with app.app_context():
                car_to_delete = db.session.get(Car, test_car_id)
                if car_to_delete:
                    db.session.delete(car_to_delete)
                    db.session.commit()
                    print(f"CLEANUP: Car ID {test_car_id} was found and force-deleted.")
                else:
                    print(f"CLEANUP: Car ID {test_car_id} was already deleted by the test.")

def test_admin_create_car_fail_empty_field(driver_setup):
    """
    Test Case (NEGATIVE): Admin cannot create a car with an empty required field.
    Goal: Verify that browser-side HTML5 validation prevents form submission
    if a required field (e.g., 'make') is left empty.
    """
    driver, base_url = driver_setup

    # --- 1. Act ---
    driver.get(f"{base_url}/login")
    driver.find_element(By.NAME, "email").send_keys("admin@app.com")
    driver.find_element(By.NAME, "password").send_keys("password123")
    driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
    time.sleep(1)

    driver.get(f"{base_url}/admin/car/add")
    time.sleep(1)

    # Capture the URL BEFORE submission
    url_before_submit = driver.current_url
    assert "/admin/car/add" in url_before_submit

    # driver.find_element(By.NAME, "make").send_keys("Test Make") # <-- We leave this empty
    driver.find_element(By.NAME, "model").send_keys("Test Model")
    driver.find_element(By.NAME, "year").send_keys("2025")
    driver.find_element(By.NAME, "price").send_keys("99999")
    driver.find_element(By.NAME, "mileage").send_keys("10")
    driver.find_element(By.NAME, "description").send_keys("Test Description")

    # Click the submit button
    driver.find_element(By.NAME, "submit_text").click()
    time.sleep(1)  # Wait for page to process

    # --- 2. Assert ---

    # Assert 1: We are STILL on the 'add' page.
    # We were NOT redirected to '/admin/car/edit/...'
    assert driver.current_url == url_before_submit
    print("ASSERTION PASSED: Stayed on the 'add car' page.")

    # Assert 2: The 'Car Created' flash message did NOT appear.
    page_source = driver.page_source
    assert "Автомобіль ... створено" not in page_source  # Using partial text
    print("ASSERTION PASSED: 'Car created' message did not appear.")

    # Assert 3: Check that the 'make' input is now in an 'invalid' state.
    # This confirms the HTML5 'required' attribute worked.
    try:
        driver.find_element(By.CSS_SELECTOR, "input[name='make']:invalid")
        print("ASSERTION PASSED: 'make' input field is correctly marked as :invalid.")
    except Exception as e:
        # This will fail the test if the element is NOT invalid
        print(f"Test failed. HTML5 validation did not mark the 'make' field as invalid. Error: {e}")
        assert False

def test_admin_create_car_fail_price_too_low(driver_setup):
    """
    Test Case (NEGATIVE): Admin cannot create a car with price below min.
    Goal: Verify that browser-side HTML5 validation (e.g., min="1")
    prevents form submission if the price is '0'.
    """
    driver, base_url = driver_setup

    # --- 1. Act ---
    driver.get(f"{base_url}/login")
    driver.find_element(By.NAME, "email").send_keys("admin@app.com")
    driver.find_element(By.NAME, "password").send_keys("password123")
    driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
    time.sleep(1)

    driver.get(f"{base_url}/admin/car/add")
    time.sleep(1)

    url_before_submit = driver.current_url
    assert "/admin/car/add" in url_before_submit

    driver.find_element(By.NAME, "make").send_keys("Test Make")
    driver.find_element(By.NAME, "model").send_keys("Test Model Price Zero")
    driver.find_element(By.NAME, "year").send_keys("2025")

    # We send "0", which is < "min=1"
    driver.find_element(By.NAME, "price").send_keys("0")

    driver.find_element(By.NAME, "mileage").send_keys("10")
    driver.find_element(By.NAME, "description").send_keys("Test Description")

    driver.find_element(By.NAME, "submit_text").click()
    time.sleep(1)

    # --- 2. Assert ---

    # Assert 1: We are STILL on the 'add' page.
    # (The server should have re-rendered the 'add' template)
    assert driver.current_url == url_before_submit
    print("ASSERTION PASSED: Stayed on the 'add car' page.")

    # Assert 2: The 'Car Created' flash message did NOT appear.
    page_source = driver.page_source
    assert "Автомобіль ... створено" not in page_source
    print("ASSERTION PASSED: 'Car created' message did not appear.")

    # Assert 3: Check that the 'price' input is now in an 'invalid' state.
    # This confirms the HTML5 'min="1"' attribute worked.
    try:
        driver.find_element(By.CSS_SELECTOR, "input[name='price']:invalid")
        print("ASSERTION PASSED: 'price' input field is correctly marked as :invalid.")
    except Exception as e:
        print(f"Test failed. HTML5 validation did not mark the 'price' field as invalid. Error: {e}")
        assert False
