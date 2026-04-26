from app import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='user')
    emergency_contact_name = db.Column(db.String(100))
    emergency_contact_phone = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Driver(db.Model):
    __tablename__ = 'drivers'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True)
    vehicle_type = db.Column(db.String(50), default='Car')
    vehicle_model = db.Column(db.String(100))
    license_plate = db.Column(db.String(20))
    current_lat = db.Column(db.Float, default=31.5204)
    current_lng = db.Column(db.Float, default=74.3587)
    city = db.Column(db.String(50), default='Lahore')
    is_available = db.Column(db.Boolean, default=True)
    total_ratings = db.Column(db.Integer, default=0)
    rating_sum = db.Column(db.Integer, default=0)
    
    user = db.relationship('User', backref='driver_profile', foreign_keys=[user_id])
    
    @property
    def avg_rating(self):
        if self.total_ratings == 0:
            return 5.0
        return round(self.rating_sum / self.total_ratings, 1)

class Ride(db.Model):
    __tablename__ = 'rides'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    driver_id = db.Column(db.Integer, db.ForeignKey('drivers.id'), nullable=True)
    pickup_lat = db.Column(db.Float)
    pickup_lng = db.Column(db.Float)
    dropoff_lat = db.Column(db.Float)
    dropoff_lng = db.Column(db.Float)
    pickup_address = db.Column(db.String(200))
    dropoff_address = db.Column(db.String(200))
    vehicle_type = db.Column(db.String(50), default='Economy')
    fare = db.Column(db.Float, default=0)
    final_fare = db.Column(db.Float)
    status = db.Column(db.String(20), default='requested')
    payment_method = db.Column(db.String(20), default='cash')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)
    
    user = db.relationship('User', backref='user_rides', foreign_keys=[user_id])
    driver = db.relationship('Driver', backref='driver_rides', foreign_keys=[driver_id])

class Rating(db.Model):
    __tablename__ = 'ratings'
    id = db.Column(db.Integer, primary_key=True)
    ride_id = db.Column(db.Integer, db.ForeignKey('rides.id'), unique=True)
    driver_id = db.Column(db.Integer, db.ForeignKey('drivers.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    score = db.Column(db.Integer)
    comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class PromoCode(db.Model):
    __tablename__ = 'promo_codes'
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    discount_type = db.Column(db.String(20), default='percentage')
    discount_value = db.Column(db.Float, default=0)
    min_fare = db.Column(db.Float, default=0)
    max_discount = db.Column(db.Float, nullable=True)
    usage_limit = db.Column(db.Integer, default=100)
    used_count = db.Column(db.Integer, default=0)
    expires_at = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)   # Added
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)  # Added

    def is_valid(self):
        """Check if promo code is still valid"""
        if not self.is_active:
            return False
        if self.expires_at and self.expires_at < datetime.utcnow():
            return False
        if self.usage_limit and self.used_count >= self.usage_limit:
            return False
        return True

    def calculate_discount(self, fare):
        """Calculate discount amount based on fare"""
        if not self.is_valid():
            return 0
        if fare < self.min_fare:
            return 0
        if self.discount_type == 'percentage':
            discount = fare * (self.discount_value / 100)
            if self.max_discount:
                discount = min(discount, self.max_discount)
        else:  # fixed
            discount = self.discount_value
        return min(discount, fare)

class ScheduledRide(db.Model):
    __tablename__ = 'scheduled_rides'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    pickup_address = db.Column(db.String(200))
    dropoff_address = db.Column(db.String(200))
    pickup_lat = db.Column(db.Float)
    pickup_lng = db.Column(db.Float)
    dropoff_lat = db.Column(db.Float)
    dropoff_lng = db.Column(db.Float)
    scheduled_time = db.Column(db.DateTime)
    vehicle_type = db.Column(db.String(50))
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='scheduled_rides')

class Wallet(db.Model):
    __tablename__ = 'wallets'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True)
    balance = db.Column(db.Float, default=0.0)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user = db.relationship('User', backref='wallet')

class Transaction(db.Model):
    __tablename__ = 'transactions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    amount = db.Column(db.Float)
    type = db.Column(db.String(20))  # 'add_money', 'ride_payment', 'refund'
    reference_id = db.Column(db.Integer)  # ride_id or promo_id
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref='transactions')