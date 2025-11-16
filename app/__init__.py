import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager

db = SQLAlchemy()
bcrypt = Bcrypt()
login_manager = LoginManager()
login_manager.login_view = 'main.login'
login_manager.login_message_category = 'info'


def create_app():
    app = Flask(__name__)

    app.config['SECRET_KEY'] = 'a-very-secret-key-change-it-later'
    app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static/images')
    db_user = 'postgres'
    db_pass = '1111'
    db_name = 'car_dealership_db'
    db_host = 'localhost'
    db_port = '5432'

    app.config['SQLALCHEMY_DATABASE_URI'] = f'postgresql://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)

    with app.app_context():
        from . import models
        from . import routes
        app.register_blueprint(routes.bp)

    return app