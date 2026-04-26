from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, current_user, login_required
from app import db
from app.models import User, Driver
from werkzeug.security import generate_password_hash
import re
import logging

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """User/Driver login page"""
    # If already logged in, redirect to appropriate dashboard
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
        elif current_user.role == 'driver':
            return redirect(url_for('driver.dashboard'))
        else:
            return redirect(url_for('user.dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        
        # Validation
        if not email or not password:
            flash('Please enter both email and password', 'danger')
            return redirect(url_for('auth.login'))
        
        # Find user by email
        user = User.query.filter_by(email=email).first()
        
        if user and user.check_password(password):
            # Login successful
            login_user(user)
            flash(f'Welcome back, {user.name}!', 'success')
            
            # Redirect based on role
            if user.role == 'admin':
                return redirect(url_for('admin.dashboard'))
            elif user.role == 'driver':
                # Check if driver profile exists
                driver = Driver.query.filter_by(user_id=user.id).first()
                if not driver:
                    flash('Driver profile not found. Please contact support.', 'warning')
                    return redirect(url_for('auth.logout'))
                return redirect(url_for('driver.dashboard'))
            else:
                return redirect(url_for('user.dashboard'))
        else:
            flash('Invalid email or password', 'danger')
            # Log failed attempt (optional)
            logging.warning(f"Failed login attempt for email: {email}")
    
    return render_template('login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """User registration page"""
    # If already logged in, redirect to dashboard
    if current_user.is_authenticated:
        if current_user.role == 'driver':
            return redirect(url_for('driver.dashboard'))
        elif current_user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
        else:
            return redirect(url_for('user.dashboard'))
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        terms = request.form.get('terms')
        
        # Validation
        errors = []
        
        if not name:
            errors.append('Name is required')
        elif len(name) < 2:
            errors.append('Name must be at least 2 characters')
        
        if not email:
            errors.append('Email is required')
        elif not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
            errors.append('Invalid email format')
        
        if not phone:
            errors.append('Phone number is required')
        elif not re.match(r'^03[0-9]{9}$', phone):
            errors.append('Phone number must be a valid Pakistani number (03XXXXXXXXX)')
        
        if not password:
            errors.append('Password is required')
        elif len(password) < 6:
            errors.append('Password must be at least 6 characters')
        
        if password != confirm_password:
            errors.append('Passwords do not match')
        
        if not terms:
            errors.append('You must agree to the Terms of Service')
        
        # Check if email already exists
        if User.query.filter_by(email=email).first():
            errors.append('Email already registered')
        
        # Check if phone already exists
        if User.query.filter_by(phone=phone).first():
            errors.append('Phone number already registered')
        
        if errors:
            for error in errors:
                flash(error, 'danger')
            return redirect(url_for('auth.register'))
        
        try:
            # Create new user
            user = User(
                name=name, 
                email=email, 
                phone=phone, 
                role='user',
                created_at=datetime.utcnow()
            )
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('auth.login'))
        except Exception as e:
            db.session.rollback()
            logging.error(f"Registration error: {str(e)}")
            flash('An error occurred during registration. Please try again.', 'danger')
            return redirect(url_for('auth.register'))
    
    return render_template('register.html')

@auth_bp.route('/logout')
@login_required
def logout():
    """Logout user"""
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('index'))

@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """Forgot password page"""
    if current_user.is_authenticated:
        return redirect(url_for('user.dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        user = User.query.filter_by(email=email).first()
        
        if user:
            # In production, send password reset email here
            flash('Password reset link has been sent to your email.', 'success')
            # Generate reset token and send email (implement this)
        else:
            flash('Email address not found.', 'danger')
        
        return redirect(url_for('auth.login'))
    
    return render_template('forgot_password.html')

@auth_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    """Reset password page"""
    # Implement password reset with token validation
    if request.method == 'POST':
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters', 'danger')
        elif password != confirm_password:
            flash('Passwords do not match', 'danger')
        else:
            # Update password (implement token validation first)
            flash('Password reset successful! Please login.', 'success')
            return redirect(url_for('auth.login'))
    
    return render_template('reset_password.html')

@auth_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    """Change password page for logged-in users"""
    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        # Verify current password
        if not current_user.check_password(current_password):
            flash('Current password is incorrect', 'danger')
            return redirect(url_for('auth.change_password'))
        
        # Validate new password
        if len(new_password) < 6:
            flash('New password must be at least 6 characters', 'danger')
        elif new_password != confirm_password:
            flash('New passwords do not match', 'danger')
        else:
            # Update password
            current_user.set_password(new_password)
            db.session.commit()
            flash('Password changed successfully!', 'success')
            return redirect(url_for('user.dashboard'))
    
    return render_template('change_password.html')

@auth_bp.route('/driver/login', methods=['GET', 'POST'])
def driver_login():
    """Driver-specific login page"""
    if current_user.is_authenticated:
        if current_user.role == 'driver':
            return redirect(url_for('driver.dashboard'))
        else:
            return redirect(url_for('auth.login'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        
        user = User.query.filter_by(email=email, role='driver').first()
        
        if user and user.check_password(password):
            login_user(user)
            flash(f'Welcome back, {user.name}!', 'success')
            return redirect(url_for('driver.dashboard'))
        else:
            flash('Invalid driver credentials', 'danger')
    
    return render_template('driver_login.html')