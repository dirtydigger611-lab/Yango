from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user, login_user
from app import db
from app.models import Driver, Ride, User
from datetime import datetime
import logging

driver_bp = Blueprint('driver', __name__)

@driver_bp.route('/register', methods=['GET', 'POST'])
def register_driver():
    """Register a new driver"""
    # If already logged in, redirect to appropriate dashboard
    if current_user.is_authenticated:
        if current_user.role == 'driver':
            return redirect(url_for('driver.dashboard'))
        elif current_user.role == 'user':
            return redirect(url_for('user.dashboard'))
        elif current_user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
    
    if request.method == 'POST':
        try:
            name = request.form.get('name')
            email = request.form.get('email')
            phone = request.form.get('phone')
            password = request.form.get('password')
            vehicle_model = request.form.get('vehicle_model')
            license_plate = request.form.get('license_plate')
            city = request.form.get('city')
            vehicle_type = request.form.get('vehicle_type', 'Economy')
            
            # Validation
            if not all([name, email, phone, password, vehicle_model, license_plate, city]):
                flash('All fields are required', 'danger')
                return redirect(url_for('driver.register_driver'))
            
            if len(password) < 6:
                flash('Password must be at least 6 characters', 'danger')
                return redirect(url_for('driver.register_driver'))
            
            # Check if email already exists
            if User.query.filter_by(email=email).first():
                flash('Email already registered', 'danger')
                return redirect(url_for('driver.register_driver'))
            
            # Check if license plate already exists
            if Driver.query.filter_by(license_plate=license_plate).first():
                flash('License plate already registered', 'danger')
                return redirect(url_for('driver.register_driver'))
            
            # Create user account
            user = User(
                name=name, 
                email=email, 
                phone=phone, 
                role='driver',
                created_at=datetime.utcnow()
            )
            user.set_password(password)
            db.session.add(user)
            db.session.flush()
            
            # Create driver profile
            driver = Driver(
                user_id=user.id, 
                vehicle_type=vehicle_type,
                vehicle_model=vehicle_model, 
                license_plate=license_plate.upper(), 
                city=city, 
                current_lat=31.5204, 
                current_lng=74.3587, 
                is_available=True,
                total_ratings=0,
                rating_sum=0
            )
            db.session.add(driver)
            db.session.commit()
            
            flash('Driver registration successful! Please login.', 'success')
            return redirect(url_for('auth.login'))
            
        except Exception as e:
            db.session.rollback()
            logging.error(f"Driver registration error: {str(e)}")
            flash('An error occurred during registration. Please try again.', 'danger')
            return redirect(url_for('driver.register_driver'))
    
    return render_template('driver_register.html')

@driver_bp.route('/dashboard')
@login_required
def dashboard():
    """Driver dashboard"""
    # Check if user is a driver
    if current_user.role != 'driver':
        if current_user.role == 'user':
            return redirect(url_for('user.dashboard'))
        elif current_user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
        else:
            flash('Access denied', 'danger')
            return redirect(url_for('auth.login'))
    
    # Get driver profile
    driver = Driver.query.filter_by(user_id=current_user.id).first()
    if not driver:
        flash('Driver profile not found. Please contact support.', 'danger')
        return redirect(url_for('auth.logout'))
    
    # Get pending ride requests (status='requested')
    pending_rides = Ride.query.filter_by(status='requested', driver_id=None).order_by(Ride.created_at.asc()).all()
    
    # Get current active ride
    active_ride = Ride.query.filter_by(driver_id=driver.id).filter(
        Ride.status.in_(['accepted', 'in_progress'])
    ).first()
    
    # Get ride history
    ride_history = Ride.query.filter_by(
        driver_id=driver.id, 
        status='completed'
    ).order_by(Ride.created_at.desc()).limit(10).all()
    
    # Get today's earnings
    today = datetime.utcnow().date()
    today_rides = Ride.query.filter(
        Ride.driver_id == driver.id,
        Ride.status == 'completed',
        db.func.date(Ride.completed_at) == today
    ).all()
    today_earnings = sum(ride.fare for ride in today_rides)
    
    # Get total earnings
    total_earnings = db.session.query(db.func.sum(Ride.fare)).filter(
        Ride.driver_id == driver.id,
        Ride.status == 'completed'
    ).scalar() or 0
    
    return render_template('driver_dashboard.html', 
                         driver=driver, 
                         pending_rides=pending_rides, 
                         active_ride=active_ride, 
                         ride_history=ride_history,
                         today_earnings=today_earnings,
                         total_earnings=total_earnings)

@driver_bp.route('/accept_ride/<int:ride_id>')
@login_required
def accept_ride(ride_id):
    """Accept a ride request"""
    driver = Driver.query.filter_by(user_id=current_user.id).first()
    if not driver:
        flash('Driver profile not found', 'danger')
        return redirect(url_for('driver.dashboard'))
    
    if not driver.is_available:
        flash('You are offline. Please go online to accept rides.', 'warning')
        return redirect(url_for('driver.dashboard'))
    
    ride = Ride.query.get_or_404(ride_id)
    
    # Check if ride is still available
    if ride.status == 'requested' and ride.driver_id is None:
        ride.driver_id = driver.id
        ride.status = 'accepted'
        db.session.commit()
        flash(f'Ride #{ride.id} accepted! Proceed to pickup.', 'success')
    else:
        flash('Ride is no longer available', 'warning')
    
    return redirect(url_for('driver.dashboard'))

@driver_bp.route('/start_ride/<int:ride_id>')
@login_required
def start_ride(ride_id):
    """Start a ride (begin trip)"""
    driver = Driver.query.filter_by(user_id=current_user.id).first()
    if not driver:
        flash('Driver profile not found', 'danger')
        return redirect(url_for('driver.dashboard'))
    
    ride = Ride.query.get_or_404(ride_id)
    
    if ride.driver_id == driver.id and ride.status == 'accepted':
        ride.status = 'in_progress'
        db.session.commit()
        flash('Trip started! Head to destination.', 'success')
    else:
        flash('Cannot start this ride', 'warning')
    
    return redirect(url_for('driver.dashboard'))

@driver_bp.route('/complete_ride/<int:ride_id>')
@login_required
def complete_ride(ride_id):
    """Complete a ride"""
    driver = Driver.query.filter_by(user_id=current_user.id).first()
    if not driver:
        flash('Driver profile not found', 'danger')
        return redirect(url_for('driver.dashboard'))
    
    ride = Ride.query.get_or_404(ride_id)
    
    if ride.driver_id == driver.id and ride.status == 'in_progress':
        ride.status = 'completed'
        ride.completed_at = datetime.utcnow()
        db.session.commit()
        flash(f'Trip completed! Fare collected: Rs. {ride.fare:.0f}', 'success')
    else:
        flash('Cannot complete this ride', 'warning')
    
    return redirect(url_for('driver.dashboard'))

@driver_bp.route('/toggle_availability')
@login_required
def toggle_availability():
    """Toggle driver online/offline status"""
    driver = Driver.query.filter_by(user_id=current_user.id).first()
    if not driver:
        flash('Driver profile not found', 'danger')
        return redirect(url_for('auth.logout'))
    
    driver.is_available = not driver.is_available
    db.session.commit()
    status = 'online' if driver.is_available else 'offline'
    flash(f'You are now {status}', 'info')
    return redirect(url_for('driver.dashboard'))

@driver_bp.route('/update_location', methods=['POST'])
@login_required
def update_location():
    """Update driver's current location"""
    driver = Driver.query.filter_by(user_id=current_user.id).first()
    if not driver:
        return jsonify({'success': False, 'error': 'Driver not found'}), 404
    
    try:
        data = request.get_json()
        lat = data.get('lat')
        lng = data.get('lng')
        
        if lat is None or lng is None:
            return jsonify({'success': False, 'error': 'Invalid coordinates'}), 400
        
        driver.current_lat = lat
        driver.current_lng = lng
        db.session.commit()
        
        # Emit socket event if socketio is available
        try:
            from app.blueprints.socket_events import socketio
            socketio.emit('driver_location_update', {
                'driver_id': driver.id,
                'lat': lat,
                'lng': lng
            }, broadcast=True)
        except:
            pass
        
        return jsonify({'success': True})
    except Exception as e:
        logging.error(f"Location update error: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@driver_bp.route('/earnings')
@login_required
def earnings():
    """View driver earnings"""
    driver = Driver.query.filter_by(user_id=current_user.id).first()
    if not driver:
        flash('Driver profile not found', 'danger')
        return redirect(url_for('driver.dashboard'))
    
    # Get earnings by month
    from sqlalchemy import func
    monthly_earnings = db.session.query(
        func.strftime('%Y-%m', Ride.completed_at).label('month'),
        func.sum(Ride.fare).label('total')
    ).filter(
        Ride.driver_id == driver.id,
        Ride.status == 'completed'
    ).group_by('month').order_by('month DESC').limit(12).all()
    
    # Get today's rides
    today = datetime.utcnow().date()
    today_rides = Ride.query.filter(
        Ride.driver_id == driver.id,
        Ride.status == 'completed',
        db.func.date(Ride.completed_at) == today
    ).order_by(Ride.completed_at.desc()).all()
    
    return render_template('driver_earnings.html', 
                         driver=driver,
                         monthly_earnings=monthly_earnings,
                         today_rides=today_rides)

@driver_bp.route('/ride_history')
@login_required
def ride_history():
    """View all ride history for driver"""
    driver = Driver.query.filter_by(user_id=current_user.id).first()
    if not driver:
        flash('Driver profile not found', 'danger')
        return redirect(url_for('driver.dashboard'))
    
    rides = Ride.query.filter_by(driver_id=driver.id).order_by(Ride.created_at.desc()).all()
    return render_template('driver_ride_history.html', rides=rides)

@driver_bp.route('/profile')
@login_required
def profile():
    """Driver profile page"""
    driver = Driver.query.filter_by(user_id=current_user.id).first()
    if not driver:
        flash('Driver profile not found', 'danger')
        return redirect(url_for('driver.dashboard'))
    
    return render_template('driver_profile.html', driver=driver)

@driver_bp.route('/update_profile', methods=['POST'])
@login_required
def update_profile():
    """Update driver profile"""
    driver = Driver.query.filter_by(user_id=current_user.id).first()
    if not driver:
        flash('Driver profile not found', 'danger')
        return redirect(url_for('driver.dashboard'))
    
    try:
        vehicle_model = request.form.get('vehicle_model')
        license_plate = request.form.get('license_plate')
        city = request.form.get('city')
        
        if vehicle_model:
            driver.vehicle_model = vehicle_model
        if license_plate:
            driver.license_plate = license_plate.upper()
        if city:
            driver.city = city
        
        db.session.commit()
        flash('Profile updated successfully!', 'success')
    except Exception as e:
        flash(f'Error updating profile: {str(e)}', 'danger')
    
    return redirect(url_for('driver.profile'))

@driver_bp.route('/ratings')
@login_required
def ratings():
    """View driver ratings"""
    driver = Driver.query.filter_by(user_id=current_user.id).first()
    if not driver:
        flash('Driver profile not found', 'danger')
        return redirect(url_for('driver.dashboard'))
    
    from app.models import Rating
    ratings = Rating.query.filter_by(driver_id=driver.id).order_by(Rating.created_at.desc()).all()
    
    # Calculate rating distribution
    distribution = {5: 0, 4: 0, 3: 0, 2: 0, 1: 0}
    for rating in ratings:
        distribution[rating.score] += 1
    
    return render_template('driver_ratings.html', 
                         driver=driver, 
                         ratings=ratings,
                         distribution=distribution)