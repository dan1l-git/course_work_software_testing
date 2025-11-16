from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed
from wtforms import StringField, PasswordField, SubmitField, BooleanField, TextAreaField, IntegerField, DecimalField, \
    MultipleFileField
from wtforms.validators import DataRequired, Email, EqualTo, ValidationError, Length, NumberRange
from .models import User


class RegistrationForm(FlaskForm):
    first_name = StringField('Ім\'я', validators=[DataRequired(), Length(min=2, max=100)])
    last_name = StringField('Прізвище', validators=[DataRequired(), Length(min=2, max=100)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    phone = StringField('Телефон', validators=[DataRequired()])
    password = PasswordField('Пароль', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Підтвердіть Пароль',
                                     validators=[DataRequired(), EqualTo('password', message='Паролі повинні співпадати.')])
    submit = SubmitField('Зареєструватися')

    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('Цей email вже зареєстровано. Будь ласка, оберіть інший.')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Пароль', validators=[DataRequired()])
    remember = BooleanField('Запам\'ятати мене')
    submit = SubmitField('Увійти')

class ReviewForm(FlaskForm):
    rating = IntegerField('Рейтинг (1-5)', validators=[DataRequired(), NumberRange(min=1, max=5)])
    comment = TextAreaField('Ваш відгук', validators=[DataRequired(), Length(min=10)])
    submit = SubmitField('Залишити відгук')

class CarForm(FlaskForm):
    make = StringField('Марка', validators=[DataRequired(), Length(min=2, max=100)])
    model = StringField('Модель', validators=[DataRequired(), Length(min=1, max=100)])
    year = IntegerField('Рік', validators=[DataRequired(), NumberRange(min=1900, max=2099)])
    price = DecimalField('Ціна', validators=[DataRequired(), NumberRange(min=1)])
    mileage = IntegerField('Пробіг', validators=[DataRequired(), NumberRange(min=0)])
    description = TextAreaField('Опис', validators=[DataRequired()])
    in_stock = BooleanField('В наявності')
    submit_text = SubmitField('Зберегти Автомобіль')


class ImageUploadForm(FlaskForm):
    images = MultipleFileField('Оберіть фото (дозволено .jpg, .png)',
                               validators=[DataRequired(), FileAllowed(['jpg', 'jpeg', 'png'])])
    submit_upload = SubmitField('Завантажити Фото')