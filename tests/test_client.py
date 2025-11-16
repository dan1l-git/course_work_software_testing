import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
import threading
import time
from run import app
from app.models import Car, Orders, User, Review
from app import db

from app import create_app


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

    time.sleep(2)

    base_url = f"http://127.0.0.1:{port}"
    yield base_url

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

def test_client_add_to_favorites(driver_setup):
    """
    Test Case (POSITIVE): Client adds a car to favorites.
    Goal: Creates two cars. Verifies a client can add one to favorites
    and see it on the /my-favorites page, while the other car does not appear.
    """
    driver, base_url = driver_setup

    # --- Data for this test ---
    car_to_add_model = f"MyFavoriteCar {int(time.time())}"
    car_to_ignore_model = f"NotMyFavoriteCar {int(time.time())}"
    car_to_add_id = None
    car_to_ignore_id = None

    client_email = "client@app.com"
    client_password = "password123"

    try:
        # --- 1. Arrange (Create two new cars) ---
        print(f"SETUP: Creating cars: {car_to_add_model}, {car_to_ignore_model}")
        with app.app_context():
            car_to_add = Car(
                make="FavMake",
                model=car_to_add_model,
                year=2025,
                price=11111,
                mileage=1,
                description="Car to be favorited",
                in_stock=True
            )
            car_to_ignore = Car(
                make="IgnMake",
                model=car_to_ignore_model,
                year=2025,
                price=22222,
                mileage=1,
                description="Car to be ignored",
                in_stock=True
            )
            db.session.add_all([car_to_add, car_to_ignore])
            db.session.commit()

            car_to_add_id = car_to_add.id
            car_to_ignore_id = car_to_ignore.id

            print(f"SETUP: Car to Add (ID: {car_to_add_id}), Car to Ignore (ID: {car_to_ignore_id})")

        assert car_to_add_id is not None
        assert car_to_ignore_id is not None

        # --- 2. Act ---
        driver.get(f"{base_url}/login")
        driver.find_element(By.NAME, "email").send_keys(client_email)
        driver.find_element(By.NAME, "password").send_keys(client_password)
        driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
        time.sleep(1)

        driver.get(f"{base_url}/car/{car_to_add_id}")
        time.sleep(1)
        driver.find_element(By.XPATH, "//button[contains(text(), 'Додати в Обране')]").click()
        time.sleep(1)

        driver.get(f"{base_url}/my-favorites")
        time.sleep(1)

        # --- 3. Assert (Verify) ---
        page_source = driver.page_source

        # Check 1: Is the new car (FavoriteCar) on the favorites page?
        assert car_to_add_model in page_source

        # Check 2: Is the "empty" message GONE?
        assert "Ви ще не додали жодного авто" not in page_source

        # Check 3: Is the other car (IgnoredCar) NOT on the page?
        assert car_to_ignore_model not in page_source

        print(f"ASSERTION PASSED: {car_to_add_model} was favorited, {car_to_ignore_model} was not.")
    finally:
        # --- 4. Cleanup ---
        print("CLEANUP: Removing favorite links and test cars...")
        with app.app_context():
            try:
                client_user = User.query.filter_by(email=client_email).first()
                if car_to_add_id and client_user:
                    car_to_remove = db.session.get(Car, car_to_add_id)
                    if car_to_remove and car_to_remove in client_user.favorite_cars:
                        client_user.favorite_cars.remove(car_to_remove)
                        print(f"CLEANUP: Removed car {car_to_add_id} from user's favorites.")
                if car_to_add_id:
                    car1 = db.session.get(Car, car_to_add_id)
                    if car1:
                        db.session.delete(car1)
                        print(f"CLEANUP: Deleting car {car_to_add_id}.")
                if car_to_ignore_id:
                    car2 = db.session.get(Car, car_to_ignore_id)
                    if car2:
                        db.session.delete(car2)
                        print(f"CLEANUP: Deleting car {car_to_ignore_id}.")

                db.session.commit()
                print("CLEANUP: Commit successful.")
            except Exception as e:
                print(f"CLEANUP FAILED: An error occurred: {e}")
                db.session.rollback()

def test_client_remove_from_favorites(driver_setup):
    """
    Test Case (POSITIVE): Client removes a car from favorites.
    Goal: Programmatically adds a car to a client's favorites, then verifies
    the client can remove it via the UI and the favorites list becomes empty.
    """
    driver, base_url = driver_setup

    # --- Data for this test ---
    test_model_name = f"CarToRemove {int(time.time())}"
    test_car_id = None
    client_email = "client@app.com"
    client_password = "password123"

    try:
        # --- 1. Arrange (Create car AND add to favorites) ---
        print(f"SETUP: Creating car {test_model_name}...")
        with app.app_context():
            client_user = User.query.filter_by(email=client_email).first()
            if not client_user:
                assert False, f"TEST SETUP FAILED: User {client_email} not found in DB."

            # Create the car
            new_car = Car(
                make="RemoveMake",
                model=test_model_name,
                year=2000,
                price=500,
                mileage=500,
                description="This car will be removed from favorites",
                in_stock=True
            )
            db.session.add(new_car)
            client_user.favorite_cars.append(new_car)
            db.session.commit()

            test_car_id = new_car.id
            print(f"SETUP: Car ID {test_car_id} created AND ADDED to client's favorites.")

        assert test_car_id is not None

        # --- 2. Act ---
        driver.get(f"{base_url}/login")
        driver.find_element(By.NAME, "email").send_keys(client_email)
        driver.find_element(By.NAME, "password").send_keys(client_password)
        driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
        time.sleep(1)

        driver.get(f"{base_url}/my-favorites")
        time.sleep(1)

        page_source_before = driver.page_source

        assert test_model_name in page_source_before
        assert "Ви ще не додали жодного авто" not in page_source_before
        print("ASSERTION PASSED: Pre-condition: Car is correctly in favorites list.")

        remove_button = driver.find_element(
            By.XPATH,
            f"//form[contains(@action, '/favorites/toggle/{test_car_id}')]/button"
        )
        remove_button.click()
        time.sleep(1)

        # --- 3. Assert ---
        page_source_after = driver.page_source

        # Assert 1: Is the "empty" message NOW visible?
        assert "Ви ще не додали жодного авто до списку обраного." in page_source_after

        # Assert 2 (THE FIX): Is the car GONE from the list?
        car_list_html = driver.find_element(By.CLASS_NAME, "car-list").get_attribute('innerHTML')
        assert test_model_name not in car_list_html

        # Assert 3 (New, good practice): Check that the flash message appeared.
        assert f"{test_model_name} видалено зі списку" in page_source_after

        print("ASSERTION PASSED: Car successfully removed from favorites.")

    finally:
        # --- 4. Cleanup ---
        print("CLEANUP: Deleting test car...")
        with app.app_context():
            if test_car_id:
                car_to_delete = db.session.get(Car, test_car_id)
                if car_to_delete:
                    client_user = User.query.filter_by(email=client_email).first()

                    if client_user and car_to_delete in client_user.favorite_cars:
                        client_user.favorite_cars.remove(car_to_delete)
                        print(f"CLEANUP: Force-removed favorite link (test may have failed).")

                    db.session.delete(car_to_delete)
                    db.session.commit()
                    print(f"CLEANUP: Deleted car ID {test_car_id}.")
                else:
                    print(f"CLEANUP: Car ID {test_car_id} was already deleted.")

def test_credit_calculator_dynamic_update(driver_setup):
    """
    Test Case (POSITIVE): Credit Calculator (JavaScript Test).
    Goal: Verify that the monthly payment text on a car's detail page
    updates dynamically and correctly when the form inputs are changed.
    """
    driver, base_url = driver_setup

    # --- Data for this test ---
    # We create a car with a known price
    test_car_price = 50000.00
    test_model_name = f"CalculatorTestCar {int(time.time())}"
    test_car_id = None

    # We define our test inputs
    new_down_payment = 10000
    new_term_months = 60

    # We assume the same 5% simple interest from the original test
    interest_rate = 0.05

    try:
        # --- 1. Arrange ---
        print(f"SETUP: Creating car {test_model_name} with price {test_car_price}...")
        with app.app_context():
            new_car = Car(
                make="CalcMake",
                model=test_model_name,
                year=2025,
                price=test_car_price,
                mileage=1,
                description="Calculator test car",
                in_stock=True
            )
            db.session.add(new_car)
            db.session.commit()
            test_car_id = new_car.id
            print(f"SETUP: Car created with ID: {test_car_id}")

        assert test_car_id is not None

        # --- 2. Act ---
        driver.get(f"{base_url}/car/{test_car_id}")
        time.sleep(1)

        down_payment_input = driver.find_element(By.ID, "downPayment")
        term_slider = driver.find_element(By.ID, "loanTerm")
        monthly_payment_display = driver.find_element(By.ID, "monthlyPayment")

        down_payment_input.clear()
        down_payment_input.send_keys(str(new_down_payment))

        # Change Term Slider (RELIABLE JAVASCRIPT METHOD)
        # This is much faster and more stable than sending keys.
        # It sets the slider's value directly, then triggers the
        # 'input' event that the JS calculator is likely listening for.
        driver.execute_script(
            "arguments[0].value = arguments[1];"
            "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));",
            term_slider,
            str(new_term_months)
        )

        time.sleep(0.5)

        # --- 3. Assert  ---

        loan_amount = float(test_car_price) - float(new_down_payment)
        loan_years = float(new_term_months) / 12
        total_interest = loan_amount * interest_rate * loan_years
        total_payment = loan_amount + total_interest
        monthly_payment = total_payment / float(new_term_months)

        expected_payment = f"${monthly_payment:.2f}"
        actual_payment = monthly_payment_display.text

        print(f"DEBUG: Price={test_car_price}, Down={new_down_payment}, Term={new_term_months}")
        print(f"DEBUG: Loan={loan_amount}, Interest={total_interest}, Total={total_payment}")
        print(f"DEBUG: Expected='{expected_payment}', Actual='{actual_payment}'")

        assert actual_payment == expected_payment
        print("ASSERTION PASSED: Calculator updated dynamically and correctly.")

    finally:
        # --- 4. Cleanup ---
        if test_car_id:
            print(f"CLEANUP: Deleting car ID {test_car_id}...")
            with app.app_context():
                car_to_delete = db.session.get(Car, test_car_id)
                if car_to_delete:
                    db.session.delete(car_to_delete)
                    db.session.commit()
                    print(f"CLEANUP: Deleted car ID {test_car_id}.")
                else:
                    print(f"CLEANUP: Car ID {test_car_id} not found.")

def test_client_order_car_success(driver_setup):
    """
    Test Case (POSITIVE): Successful Car Purchase (Order).
    Goal: Verify a client can log in, order a dynamically created car,
    and see the success page. Also verifies the car is removed from the index.
    """
    driver, base_url = driver_setup

    # --- Data for this test ---
    test_make = "OrderMake"
    test_model_name = f"OrderTestCar {int(time.time())}"
    test_car_id = None

    client_email = "client@app.com"
    client_password = "password123"
    client_first_name = "Клієнт"

    try:
        # --- 1. Arrange (Create a car to be sold) ---
        print(f"SETUP: Creating car {test_model_name} (in_stock=True)...")
        with app.app_context():
            new_car = Car(
                make=test_make,
                model=test_model_name,
                year=2024,
                price=33333,
                mileage=1,
                description="A car to be ordered",
                in_stock=True  # <-- CRITICAL: Must be in stock to be orderable
            )
            db.session.add(new_car)
            db.session.commit()
            test_car_id = new_car.id
            print(f"SETUP: Car created with ID: {test_car_id}")

        assert test_car_id is not None

        # --- 2. Act ---
        driver.get(f"{base_url}/login")
        driver.find_element(By.NAME, "email").send_keys(client_email)
        driver.find_element(By.NAME, "password").send_keys(client_password)
        driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
        time.sleep(1)

        driver.get(f"{base_url}/car/{test_car_id}")

        driver.find_element(By.XPATH, "//a[contains(text(), 'Замовити')]").click()

        time.sleep(1)
        alert = driver.switch_to.alert
        alert.accept()

        time.sleep(1)

        # --- 3. Assert  ---

        # Check 1: Were we redirected to the success page?
        # The original test checked for "/order/success/", so we keep that.
        assert "/order/success/" in driver.current_url

        # Check 2: Does the page show the *dynamic* success message?
        page_source = driver.page_source
        assert f"Дякуємо, {client_first_name}!" in page_source
        assert "Ви замовили: " in page_source
        assert test_make in page_source
        assert test_model_name in page_source

        # Go back to the main page
        driver.get(f"{base_url}/")

        # Check 3: Is the car GONE from the index page (because in_stock=False)?
        page_source = driver.page_source
        assert test_model_name not in page_source
        print(f"ASSERTION PASSED: Car {test_model_name} successfully ordered.")
    finally:
        # --- 4. Cleanup ---
        if test_car_id:
            print(f"CLEANUP: Deleting car ID {test_car_id} and related orders...")
            with app.app_context():

                # 1. Find and delete the child 'Order' objects FIRST
                orders_to_delete = Orders.query.filter_by(car_id=test_car_id).all()
                if orders_to_delete:
                    for order in orders_to_delete:
                        db.session.delete(order)
                    print(f"CLEANUP: Deleted {len(orders_to_delete)} related order(s).")

                # 2. Find and delete the parent 'Car' object SECOND
                car_to_delete = db.session.get(Car, test_car_id)
                if car_to_delete:
                    db.session.delete(car_to_delete)
                    print(f"CLEANUP: Deleted car ID {test_car_id}.")

                # 3. Commit the deletions ONCE at the end
                try:
                    db.session.commit()
                    print("CLEANUP: Commit successful.")
                except Exception as e:
                    print(f"CLEANUP FAILED: An error occurred during commit: {e}")
                    db.session.rollback()

def test_client_leave_review(driver_setup):
    """
    Test Case (POSITIVE): Client leaves a review.
    Goal: Verify a client can log in, submit a review (rating and comment)
    for a car, and see that review appear on the page immediately.
    """
    driver, base_url = driver_setup

    # --- Data for this test ---
    test_model_name = f"ReviewTestCar {int(time.time())}"
    test_car_id = None

    # We make the comment unique to be sure we're asserting on it
    test_comment_text = f"Це чудовий тестовий відгук! ID: {int(time.time())}"
    test_rating = "5"

    client_email = "client@app.com"
    client_password = "password123"
    client_first_name = "Клієнт"

    try:
        # --- 1. Arrange ---
        print(f"SETUP: Creating car {test_model_name}...")
        with app.app_context():
            new_car = Car(
                make="ReviewMake",
                model=test_model_name,
                year=2025,
                price=12345,
                mileage=1,
                description="Car to be reviewed",
                in_stock=True
            )
            db.session.add(new_car)
            db.session.commit()
            test_car_id = new_car.id
            print(f"SETUP: Car created with ID: {test_car_id}")

        assert test_car_id is not None

        # --- 2. Act (Login) ---
        driver.get(f"{base_url}/login")
        driver.find_element(By.NAME, "email").send_keys(client_email)
        driver.find_element(By.NAME, "password").send_keys(client_password)
        driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
        time.sleep(1)

        driver.get(f"{base_url}/car/{test_car_id}")
        time.sleep(1)

        page_source_before = driver.page_source

        assert "Для цього авто ще немає відгуків." in page_source_before
        print("ASSERTION PASSED: Pre-condition: Car has no reviews.")

        rating_input = driver.find_element(By.NAME, "rating")
        comment_input = driver.find_element(By.NAME, "comment")
        submit_button = driver.find_element(By.NAME, "submit")

        rating_input.send_keys(test_rating)
        comment_input.send_keys(test_comment_text)
        submit_button.click()

        time.sleep(1)

        # --- 3. Assert ---
        page_source_after = driver.page_source

        # Check 1: "Empty" message is gone
        assert "Для цього авто ще немає відгуків." not in page_source_after

        # Check 2: Our unique comment is now visible
        assert test_comment_text in page_source_after

        # Check 3: Our rating is visible
        assert f"Рейтинг: {test_rating}/5" in page_source_after

        # Check 4: Our name is visible
        assert f"(від {client_first_name})" in page_source_after

        print(f"ASSERTION PASSED: Review '{test_comment_text}' successfully posted.")

    finally:
        # --- 4. Cleanup ---
        print(f"CLEANUP: Deleting reviews and car ID {test_car_id}...")
        with app.app_context():
            try:
                reviews = Review.query.filter_by(car_id=test_car_id).all()
                if reviews:
                    for r in reviews:
                        db.session.delete(r)
                    print(f"CLEANUP: Deleted {len(reviews)} review(s).")

                car = db.session.get(Car, test_car_id)
                if car:
                    db.session.delete(car)
                    print(f"CLEANUP: Deleted car ID {test_car_id}.")

                db.session.commit()
                print("CLEANUP: Commit successful.")

            except ImportError:
                print("CLEANUP FAILED: 'Review' model not imported. Please import 'Review' from 'app.models'.")
                db.session.rollback()
            except Exception as e:
                print(f"CLEANUP FAILED: An error occurred: {e}")
                db.session.rollback()

def test_client_review_fail_rating_out_of_range(driver_setup):
    """
    Test Case (NEGATIVE): Client cannot submit a review with an invalid rating (e.g., > 5).
    Goal: Verify that browser-side HTML5 validation (e.g., max="5")
    prevents form submission for the review.
    """
    driver, base_url = driver_setup

    # --- Data for this test ---
    test_model_name = f"ReviewFailCar {int(time.time())}"
    test_car_id = None
    test_comment_text = "Цей невалідний відгук не має бути опублікований."
    invalid_rating = "6"  # Це > "max=5"

    client_email = "client@app.com"
    client_password = "password123"

    try:
        # --- 1. Arrange ---
        print(f"SETUP: Creating car {test_model_name}...")
        with app.app_context():
            new_car = Car(
                make="ReviewFailMake",
                model=test_model_name,
                year=2025,
                price=12345,
                in_stock=True
            )
            db.session.add(new_car)
            db.session.commit()
            test_car_id = new_car.id
            print(f"SETUP: Car created with ID: {test_car_id}")

        assert test_car_id is not None

        # --- 2. Act ---
        driver.get(f"{base_url}/login")
        driver.find_element(By.NAME, "email").send_keys(client_email)
        driver.find_element(By.NAME, "password").send_keys(client_password)
        driver.find_element(By.CSS_SELECTOR, "input[type='submit']").click()
        time.sleep(1)

        car_page_url = f"{base_url}/car/{test_car_id}"
        driver.get(car_page_url)
        time.sleep(1)

        page_source_before = driver.page_source
        assert "Для цього авто ще немає відгуків." in page_source_before

        rating_input = driver.find_element(By.NAME, "rating")
        comment_input = driver.find_element(By.NAME, "comment")
        submit_button = driver.find_element(By.NAME, "submit")

        rating_input.send_keys(invalid_rating)
        comment_input.send_keys(test_comment_text)
        submit_button.click()

        time.sleep(1)

        # --- 3. Assert ---

        # Assert 1: We are STILL on the car page (no redirect)
        assert driver.current_url == car_page_url
        print("ASSERTION PASSED: Stayed on the car detail page.")

        # Assert 2: The invalid review comment did NOT appear
        page_source_after = driver.page_source
        assert test_comment_text not in page_source_after
        # The "empty" message should still be there
        assert "Для цього авто ще немає відгуків." in page_source_after
        print("ASSERTION PASSED: Invalid review was not posted.")

        # Assert 3: (THE KEY) Check that the 'rating' input is in an 'invalid' state
        try:
            driver.find_element(By.CSS_SELECTOR, "input[name='rating']:invalid")
            print("ASSERTION PASSED: 'rating' input field is correctly marked as :invalid.")
        except Exception as e:
            assert False, f"Test failed. HTML5 validation did not mark 'rating' as invalid. Error: {e}"

    finally:
        # --- 4. Cleanup---
        print(f"CLEANUP: Deleting reviews and car ID {test_car_id}...")
        with app.app_context():
            try:
                reviews = Review.query.filter_by(car_id=test_car_id).all()
                if reviews:
                    for r in reviews:
                        db.session.delete(r)
                    print(f"CLEANUP: Deleted {len(reviews)} review(s).")

                car = db.session.get(Car, test_car_id)
                if car:
                    db.session.delete(car)
                    print(f"CLEANUP: Deleted car ID {test_car_id}.")

                db.session.commit()
                print("CLEANUP: Commit successful.")

            except Exception as e:
                print(f"CLEANUP FAILED: An error occurred: {e}")
                db.session.rollback()