from app import create_app, db
from app.models import User, Car, CarImage, Review
import copy

USERS_DATA = [
    {
        "email": "admin@app.com", "first_name": "Адмін", "last_name": "Адміненко",
        "phone": "+380001112233", "password": "password123", "is_admin": True
    },
    {
        "email": "client@app.com", "first_name": "Клієнт", "last_name": "Клієнтенко",
        "phone": "+380998887766", "password": "password123", "is_admin": False
    }
]

CARS_DATA = [
    {
        "make": "Tesla", "model": "Model Y", "year": 2023, "price": 45000.00,
        "mileage": 1500, "in_stock": True, "description": "Повний опис Tesla Model Y.",
        "images": ["images/tesla_model_y.jpg", "images/tesla_interior.jpg"]
    },
    {
        "make": "Toyota", "model": "Camry", "year": 2022, "price": 28000.00,
        "mileage": 12000, "in_stock": True, "description": "Повний опис Toyota Camry.",
        "images": ["images/toyota_camry.jpg"]
    },
    {
        "make": "BMW", "model": "X5", "year": 2021, "price": 62000.00,
        "mileage": 25000, "in_stock": True, "description": "Повний опис BMW X5.",
        "images": ["images/bmw_x5.jpg"]
    }
]


def initialize_database(app):
    print("Починаю ініціалі-зацію...")
    with app.app_context():
        db.session.execute(db.text('DROP TABLE IF EXISTS user_favorites CASCADE'))
        db.session.execute(db.text('DROP TABLE IF EXISTS reviews CASCADE'))
        db.session.execute(db.text('DROP TABLE IF EXISTS orders CASCADE'))
        db.session.execute(db.text('DROP TABLE IF EXISTS car_images CASCADE'))
        db.session.execute(db.text('DROP TABLE IF EXISTS cars CASCADE'))
        db.session.execute(db.text('DROP TABLE IF EXISTS users CASCADE'))
        print("Старі таблиці успішно видалено (через CASCADE).")

        db.create_all()
        print("Нові таблиці (...) створено.")
        db.session.commit()

        created_users = {}
        for user_data_original in USERS_DATA:
            user_data = copy.deepcopy(user_data_original)
            password = user_data.pop("password")
            user = User(**user_data)
            user.set_password(password)
            db.session.add(user)
            created_users[user.email] = user

        db.session.commit()
        print(f"Додано {len(created_users)} користувачів (включаючи адміна).")

        created_cars = {}
        for car_data_original in CARS_DATA:
            car_data = copy.deepcopy(car_data_original)
            images_list = car_data.pop("images")
            car = Car(**car_data)
            db.session.add(car)
            for img_url in images_list:
                image = CarImage(image_url=img_url, car=car)
                db.session.add(image)
            created_cars[car.model] = car

        db.session.commit()
        print(f"Додано {len(created_cars)} машин та їхні зображення.")

        client_user = created_users["client@app.com"]
        tesla_car = created_cars["Model Y"]
        review = Review(
            rating=5,
            comment="Чудова машина!",
            author=client_user,
            car=tesla_car
        )
        db.session.add(review)

        db.session.commit()
        print("Усі зміни збережено в БД.")

    print("Ініціалізація завершена успішно!")


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        initialize_database(app)