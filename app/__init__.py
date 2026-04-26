from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
import os

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = 'yango-pakistan-secret-key'
    
    # Ensure instance folder exists
    instance_path = os.path.join(os.getcwd(), 'instance')
    os.makedirs(instance_path, exist_ok=True)
    
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{os.path.join(instance_path, "yango.db")}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_recycle': 280}

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please login to access this page'
    csrf.init_app(app)

    from app.models import User
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Register blueprints
    from app.blueprints.auth import auth_bp
    from app.blueprints.user import user_bp
    from app.blueprints.driver import driver_bp
    from app.blueprints.api import api_bp
    from app.blueprints.admin import admin_bp
    
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(user_bp, url_prefix='/user')
    app.register_blueprint(driver_bp, url_prefix='/driver')
    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(admin_bp)

    # Add root route
    @app.route('/')
    def index():
        return render_template('index.html')

    # Initialize SocketIO
    from app.blueprints.socket_events import init_socketio
    init_socketio(app)

    # Create tables and seed data
    with app.app_context():
        db.create_all()
        
        # Seed sample drivers if none exist
        from app.models import Driver, User, PromoCode
        from datetime import datetime, timedelta
        
        # Create admin user if not exists
        if not User.query.filter_by(email='admin@yango.pk').first():
            admin_user = User(
                name='Admin',
                email='admin@yango.pk',
                phone='03000000000',
                role='admin'
            )
            admin_user.set_password('admin123')
            db.session.add(admin_user)
            print("Admin user created: admin@yango.pk / admin123")
        
        if Driver.query.count() == 0:
            driver_data = [
                {'name': 'Ali Khan', 'email': 'ali@yango.pk', 'phone': '03001234567', 'vehicle': 'Toyota Corolla', 'plate': 'LEJ-1234', 'lat': 31.5204, 'lng': 74.3587, 'city': 'Lahore'},
                {'name': 'Sara Ahmed', 'email': 'sara@yango.pk', 'phone': '03007654321', 'vehicle': 'Honda Civic', 'plate': 'LEJ-5678', 'lat': 31.5497, 'lng': 74.3436, 'city': 'Lahore'},
                {'name': 'Bilal Riaz', 'email': 'bilal@yango.pk', 'phone': '03111234567', 'vehicle': 'Suzuki Swift', 'plate': 'ISB-9012', 'lat': 33.6844, 'lng': 73.0479, 'city': 'Islamabad'},
            ]
            for d in driver_data:
                user = User(email=d['email'], name=d['name'], phone=d['phone'], role='driver')
                user.set_password('driver123')
                db.session.add(user)
                db.session.flush()
                driver = Driver(user_id=user.id, vehicle_type='Car', vehicle_model=d['vehicle'], 
                              license_plate=d['plate'], current_lat=d['lat'], current_lng=d['lng'], 
                              city=d['city'], is_available=True)
                db.session.add(driver)
            
            # Add sample promo code
            promo = PromoCode(
                code='WELCOME50',
                discount_type='percentage',
                discount_value=20,
                min_fare=200,
                max_discount=150,
                usage_limit=100,
                expires_at=datetime.utcnow() + timedelta(days=30),
                is_active=True
            )
            db.session.add(promo)
            db.session.commit()
            print("Database seeded with sample data!")

    return app