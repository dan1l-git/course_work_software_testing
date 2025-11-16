from flask import Blueprint, render_template, request, redirect, url_for, flash
from .models import db, User, Car, Orders, Review, CarImage, user_favorites
import os
from werkzeug.utils import secure_filename
from flask import current_app
from .forms import RegistrationForm, LoginForm, ReviewForm, CarForm, ImageUploadForm
from flask_login import login_user, logout_user, current_user, login_required
from sqlalchemy.exc import IntegrityError

# Create blueprint
bp = Blueprint('main', __name__)


# --- 1. Authentication Routes ---

@bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            first_name=form.first_name.data,
            last_name=form.last_name.data,
            email=form.email.data,
            phone=form.phone.data,
            is_admin=False
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Ваш акаунт успішно створено! Тепер ви можете увійти.', 'success')
        return redirect(url_for('main.login'))

    return render_template('register.html', title='Реєстрація', form=form)


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()

        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            flash('Ви успішно увійшли.', 'success')

            if user.is_admin:
                return redirect(url_for('main.admin_dashboard'))
            else:
                return redirect(url_for('main.index'))
        else:
            flash('Вхід не вдався. Будь ласка, перевірте email та пароль.', 'danger')

    return render_template('login.html', title='Вхід', form=form)


@bp.route('/logout')
def logout():
    logout_user()
    flash('Ви вийшли з акаунту.', 'info')
    return redirect(url_for('main.index'))


# --- 2. Main Public Routes ---

@bp.route('/')
def index():
    cars = Car.query.filter_by(in_stock=True).all()
    return render_template('index.html', cars=cars)


@bp.route('/car/<int:car_id>', methods=['GET', 'POST'])
def car_details(car_id):
    car = Car.query.get_or_404(car_id)
    review_form = ReviewForm()

    # Handle review form
    if review_form.validate_on_submit() and current_user.is_authenticated:
        new_review = Review(
            rating=review_form.rating.data,
            comment=review_form.comment.data,
            author=current_user,
            car=car
        )
        db.session.add(new_review)
        db.session.commit()
        flash('Дякуємо за ваш відгук!', 'success')
        return redirect(url_for('main.car_details', car_id=car.id))

    # Check favorites
    is_in_favorites = False
    if current_user.is_authenticated:
        is_in_favorites = current_user.favorite_cars.filter_by(id=car.id).count() > 0

    return render_template(
        'car_details.html',
        car=car,
        review_form=review_form,
        is_in_favorites=is_in_favorites
    )


# --- 3. Client Routes ---

@bp.route('/order/car/<int:car_id>')
@login_required
def order_car(car_id):
    car = Car.query.get_or_404(car_id)
    if not car.in_stock:
        flash('Цей автомобіль вже зарезервовано.', 'warning')
        return redirect(url_for('main.index'))

    new_order = Orders(customer=current_user, ordered_car=car)
    car.in_stock = False

    db.session.add(new_order)
    db.session.add(car)
    db.session.commit()

    return redirect(url_for('main.order_success', order_id=new_order.id))


@bp.route('/order/success/<int:order_id>')
@login_required
def order_success(order_id):
    order = Orders.query.get_or_404(order_id)
    if order.customer.id != current_user.id:
        flash('Ви не маєте доступу до цього замовлення.', 'danger')
        return redirect(url_for('main.index'))
    return render_template('order_success.html', order=order)


@bp.route('/favorites/toggle/<int:car_id>', methods=['POST'])
@login_required
def toggle_favorite(car_id):
    car = Car.query.get_or_404(car_id)
    if current_user.favorite_cars.filter_by(id=car.id).count() > 0:
        current_user.favorite_cars.remove(car)
        flash(f'{car.make} {car.model} видалено зі списку бажаного.', 'info')
    else:
        current_user.favorite_cars.append(car)
        flash(f'{car.make} {car.model} додано до списку бажаного!', 'success')
    db.session.commit()
    return redirect(request.referrer or url_for('main.index'))


@bp.route('/my-favorites')
@login_required
def my_favorites():
    cars = current_user.favorite_cars.all()
    return render_template('my_favorites.html', cars=cars)


# --- 4. Admin Routes ---

def admin_required(f):
    # Admin-only decorator
    from functools import wraps
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin:
            flash('У вас немає доступу до цієї сторінки.', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)

    return decorated_function


@bp.route('/admin')
@admin_required
def admin_dashboard():
    # READ (List)
    cars = Car.query.order_by(Car.id.desc()).all()
    users = User.query.all()
    return render_template('admin_dashboard.html', cars=cars, users=users)


# --- CREATE Route ---
@bp.route('/admin/car/add', methods=['GET', 'POST'])
@admin_required
def add_car():
    form = CarForm()
    if form.validate_on_submit():
        new_car = Car(
            make=form.make.data,
            model=form.model.data,
            year=form.year.data,
            price=form.price.data,
            mileage=form.mileage.data,
            description=form.description.data,
            in_stock=form.in_stock.data
        )
        db.session.add(new_car)
        db.session.commit()

        flash(f'Автомобіль {new_car.make} {new_car.model} створено. Тепер додайте фото.', 'success')
        return redirect(url_for('main.edit_car', car_id=new_car.id))

    return render_template('admin_car_form.html', title='Додати Нове Авто', text_form=form)


# --- UPDATE Route ---
@bp.route('/admin/car/edit/<int:car_id>', methods=['GET', 'POST'])
@admin_required
def edit_car(car_id):
    car = Car.query.get_or_404(car_id)
    text_form = CarForm(obj=car)
    upload_form = ImageUploadForm()

    if text_form.submit_text.data and text_form.validate_on_submit():
        text_form.populate_obj(car) # Update car object with form data
        db.session.commit()
        flash('Текстові дані автомобіля оновлено!', 'success')
        return redirect(url_for('main.edit_car', car_id=car.id))

    # --- Handle Image Upload Form ---
    if upload_form.submit_upload.data and upload_form.validate():
        for file in upload_form.images.data:
            # Make filename safe
            filename = secure_filename(file.filename)
            # Create path to save file
            save_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)

            # Save the file
            file.save(save_path)

            # Create path for DB (relative to 'static' folder)
            db_path = f'images/{filename}'

            # Create CarImage entry in DB
            new_image = CarImage(image_url=db_path, car=car)
            db.session.add(new_image)

        db.session.commit()
        flash('Фотографії успішно завантажено!', 'success')
        return redirect(url_for('main.edit_car', car_id=car.id))

    # On GET request, just show the page
    return render_template(
        'admin_car_form.html',
        title='Редагувати Автомобіль',
        text_form=text_form,  # Pass text_form
        upload_form=upload_form, # Pass upload_form
        car=car
    )

# --- DELETE Route ---
@bp.route('/admin/car/delete/<int:car_id>', methods=['POST'])
@admin_required
def delete_car(car_id):
    car = Car.query.get_or_404(car_id)
    db.session.execute(user_favorites.delete().where(user_favorites.c.car_id == car.id))

    try:
        # Try to delete the car
        db.session.delete(car)
        db.session.commit()
        flash('Автомобіль видалено.', 'success')
    except IntegrityError:
        # This catches errors if the car is tied to an Order
        db.session.rollback()
        flash('Неможливо видалити авто: з ним пов\'язані існуючі замовлення.', 'danger')

    return redirect(url_for('main.admin_dashboard'))


@bp.route('/admin/image/delete/<int:image_id>', methods=['POST'])
@admin_required
def delete_image(image_id):
    image = CarImage.query.get_or_404(image_id)
    car_id = image.car_id # Save car_id for redirect

    # 1. Delete file from disk
    try:
        file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], os.path.basename(image.image_url))
        if os.path.exists(file_path):
            os.remove(file_path)
        else:
            flash('Файл фото не знайдено на диску.', 'warning')
    except Exception as e:
        flash(f'Помилка видалення файлу: {e}', 'danger')

    # 2. Delete record from DB
    db.session.delete(image)
    db.session.commit()

    flash('Фото видалено.', 'success')
    return redirect(url_for('main.edit_car', car_id=car_id))