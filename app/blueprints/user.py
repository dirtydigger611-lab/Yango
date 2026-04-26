from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Ride, Driver, Rating, ScheduledRide, User
from geopy.distance import geodesic
from datetime import datetime
import math

user_bp = Blueprint('user', __name__)

@user_bp.route('/rate_ride/<int:ride_id>', methods=['POST'])
@login_required
def rate_ride(ride_id):
    """Rate a completed ride"""
    ride = Ride.query.get_or_404(ride_id)
    if ride.user_id != current_user.id or ride.status != 'completed':
        flash('Cannot rate this ride', 'danger')
        return redirect(url_for('user.ride_history'))
    
    score = int(request.form.get('score'))
    comment = request.form.get('comment', '')
    
    # Check if already rated
    existing = Rating.query.filter_by(ride_id=ride_id).first()
    if existing:
        flash('Already rated', 'warning')
        return redirect(url_for('user.ride_history'))
    
    rating = Rating(
        ride_id=ride_id, 
        driver_id=ride.driver_id, 
        user_id=current_user.id, 
        score=score, 
        comment=comment
    )
    db.session.add(rating)
    
    # Update driver average
    driver = Driver.query.get(ride.driver_id)
    if driver:
        driver.total_ratings += 1
        driver.rating_sum += score
        db.session.commit()
        flash('Thank you for your rating!', 'success')
    else:
        flash('Error updating driver rating', 'danger')
    
    return redirect(url_for('user.ride_history'))

@user_bp.route('/dashboard')
@login_required
def dashboard():
    """User dashboard"""
    # Check if user is actually a user (not driver or admin)
    if current_user.role != 'user':
        if current_user.role == 'driver':
            return redirect(url_for('driver.dashboard'))
        elif current_user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
    
    recent_rides = Ride.query.filter_by(user_id=current_user.id).order_by(Ride.created_at.desc()).limit(5).all()
    return render_template('user_dashboard.html', rides=recent_rides)

@user_bp.route('/request_ride', methods=['GET', 'POST'])
@login_required
def request_ride():
    """Request a new ride"""
    if request.method == 'POST':
        try:
            pickup_lat = float(request.form.get('pickup_lat'))
            pickup_lng = float(request.form.get('pickup_lng'))
            dropoff_lat = float(request.form.get('dropoff_lat'))
            dropoff_lng = float(request.form.get('dropoff_lng'))
            pickup_address = request.form.get('pickup_address')
            dropoff_address = request.form.get('dropoff_address')
            vehicle_type = request.form.get('vehicle_type')
            
            # Calculate fare
            distance = geodesic((pickup_lat, pickup_lng), (dropoff_lat, dropoff_lng)).kilometers
            base_fare = 100
            per_km = {'Rickshaw': 30, 'Economy': 50, 'Go': 70, 'Mini': 90}
            fare = base_fare + (distance * per_km.get(vehicle_type, 50))
            
            ride = Ride(
                user_id=current_user.id,
                pickup_lat=pickup_lat, 
                pickup_lng=pickup_lng,
                dropoff_lat=dropoff_lat, 
                dropoff_lng=dropoff_lng,
                pickup_address=pickup_address, 
                dropoff_address=dropoff_address,
                vehicle_type=vehicle_type, 
                fare=round(fare, 0),
                final_fare=round(fare, 0),
                status='requested'
            )
            db.session.add(ride)
            db.session.commit()
            
            flash(f'Ride requested! Estimated fare: Rs.{round(fare, 0)}', 'success')
            return redirect(url_for('user.track_ride', ride_id=ride.id))
        except Exception as e:
            flash(f'Error requesting ride: {str(e)}', 'danger')
            return redirect(url_for('user.request_ride'))
    
    return render_template('request_ride.html')

@user_bp.route('/track_ride/<int:ride_id>')
@login_required
def track_ride(ride_id):
    """Track an active ride"""
    ride = Ride.query.get_or_404(ride_id)
    if ride.user_id != current_user.id:
        flash('Unauthorized', 'danger')
        return redirect(url_for('user.dashboard'))
    return render_template('track_ride.html', ride=ride)

@user_bp.route('/cancel_ride/<int:ride_id>')
@login_required
def cancel_ride(ride_id):
    """Cancel a ride that's still being requested"""
    ride = Ride.query.get_or_404(ride_id)
    if ride.user_id == current_user.id and ride.status == 'requested':
        ride.status = 'cancelled'
        db.session.commit()
        flash('Ride cancelled successfully', 'info')
    else:
        flash('Cannot cancel this ride', 'warning')
    return redirect(url_for('user.dashboard'))

@user_bp.route('/ride_history')
@login_required
def ride_history():
    """View all ride history"""
    rides = Ride.query.filter_by(user_id=current_user.id).order_by(Ride.created_at.desc()).all()
    return render_template('ride_history.html', rides=rides)

@user_bp.route('/schedule_ride', methods=['POST'])
@login_required
def schedule_ride():
    """Schedule a ride for future"""
    try:
        scheduled_time = datetime.strptime(request.form.get('scheduled_time'), '%Y-%m-%dT%H:%M')
        
        if scheduled_time <= datetime.utcnow():
            flash('Please select a future time', 'danger')
            return redirect(url_for('user.request_ride'))
        
        scheduled = ScheduledRide(
            user_id=current_user.id,
            pickup_address=request.form.get('pickup_address'),
            dropoff_address=request.form.get('dropoff_address'),
            pickup_lat=float(request.form.get('pickup_lat')),
            pickup_lng=float(request.form.get('pickup_lng')),
            dropoff_lat=float(request.form.get('dropoff_lat')),
            dropoff_lng=float(request.form.get('dropoff_lng')),
            scheduled_time=scheduled_time,
            vehicle_type=request.form.get('vehicle_type'),
            status='pending'
        )
        db.session.add(scheduled)
        db.session.commit()
        flash('Ride scheduled successfully! You will be notified before pickup.', 'success')
    except Exception as e:
        flash(f'Error scheduling ride: {str(e)}', 'danger')
    
    return redirect(url_for('user.dashboard'))

@user_bp.route('/get_nearby_drivers')
@login_required
def get_nearby_drivers():
    """API endpoint to get nearby drivers"""
    lat = float(request.args.get('lat', 31.5204))
    lng = float(request.args.get('lng', 74.3587))
    radius = float(request.args.get('radius', 5))
    
    drivers = Driver.query.filter_by(is_available=True).all()
    nearby = []
    
    for driver in drivers:
        if driver.current_lat and driver.current_lng:
            try:
                distance = geodesic((lat, lng), (driver.current_lat, driver.current_lng)).kilometers
                if distance <= radius:
                    nearby.append({
                        'id': driver.id,
                        'lat': driver.current_lat,
                        'lng': driver.current_lng,
                        'vehicle': driver.vehicle_model,
                        'distance': round(distance, 2),
                        'rating': driver.avg_rating
                    })
            except:
                continue
    
    return jsonify(nearby)

@user_bp.route('/estimate_fare', methods=['POST'])
@login_required
def estimate_fare():
    """Estimate fare for a ride"""
    data = request.get_json()
    pickup_lat = float(data.get('pickup_lat'))
    pickup_lng = float(data.get('pickup_lng'))
    dropoff_lat = float(data.get('dropoff_lat'))
    dropoff_lng = float(data.get('dropoff_lng'))
    vehicle_type = data.get('vehicle_type', 'Economy')
    
    try:
        distance = geodesic((pickup_lat, pickup_lng), (dropoff_lat, dropoff_lng)).kilometers
        base_fare = 100
        per_km = {'Rickshaw': 30, 'Economy': 50, 'Go': 70, 'Mini': 90}
        fare = base_fare + (distance * per_km.get(vehicle_type, 50))
        
        return jsonify({
            'fare': round(fare, 0),
            'distance': round(distance, 2),
            'currency': 'Rs.'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@user_bp.route('/profile')
@login_required
def profile():
    """User profile page"""
    return render_template('user_profile.html')

@user_bp.route('/update_profile', methods=['POST'])
@login_required
def update_profile():
    """Update user profile"""
    name = request.form.get('name')
    phone = request.form.get('phone')
    emergency_name = request.form.get('emergency_name')
    emergency_phone = request.form.get('emergency_phone')
    
    current_user.name = name
    current_user.phone = phone
    current_user.emergency_contact_name = emergency_name
    current_user.emergency_contact_phone = emergency_phone
    
    db.session.commit()
    flash('Profile updated successfully!', 'success')
    return redirect(url_for('user.profile'))

@user_bp.route('/wallet')
@login_required
def wallet():
    """User wallet page"""
    from app.models import Wallet, Transaction
    
    wallet = Wallet.query.filter_by(user_id=current_user.id).first()
    if not wallet:
        wallet = Wallet(user_id=current_user.id, balance=0)
        db.session.add(wallet)
        db.session.commit()
    
    transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.created_at.desc()).limit(20).all()
    
    return render_template('user_wallet.html', wallet=wallet, transactions=transactions)

@user_bp.route('/add_money', methods=['POST'])
@login_required
def add_money():
    """Add money to wallet"""
    from app.models import Wallet, Transaction
    
    amount = float(request.form.get('amount'))
    if amount <= 0:
        flash('Invalid amount', 'danger')
        return redirect(url_for('user.wallet'))
    
    wallet = Wallet.query.filter_by(user_id=current_user.id).first()
    if not wallet:
        wallet = Wallet(user_id=current_user.id, balance=0)
        db.session.add(wallet)
    
    wallet.balance += amount
    
    transaction = Transaction(
        user_id=current_user.id,
        amount=amount,
        type='add_money',
        reference_id=None
    )
    db.session.add(transaction)
    db.session.commit()
    
    flash(f'Rs. {amount} added to wallet successfully!', 'success')
    return redirect(url_for('user.wallet'))

@user_bp.route('/scheduled_rides')
@login_required
def scheduled_rides():
    """View scheduled rides"""
    scheduled_rides = ScheduledRide.query.filter_by(user_id=current_user.id).order_by(ScheduledRide.scheduled_time.asc()).all()
    return render_template('user_scheduled_rides.html', scheduled_rides=scheduled_rides)

@user_bp.route('/cancel_scheduled/<int:scheduled_id>')
@login_required
def cancel_scheduled(scheduled_id):
    """Cancel a scheduled ride"""
    scheduled = ScheduledRide.query.get_or_404(scheduled_id)
    if scheduled.user_id == current_user.id and scheduled.status == 'pending':
        scheduled.status = 'cancelled'
        db.session.commit()
        flash('Scheduled ride cancelled', 'success')
    return redirect(url_for('user.scheduled_rides'))