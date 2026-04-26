from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import User, Driver, Ride, PromoCode, Rating, Transaction, Wallet
from datetime import datetime, timedelta
from sqlalchemy import func
import logging

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

@admin_bp.before_request
@login_required
def check_admin():
    """Check if user has admin access"""
    if current_user.role != 'admin':
        flash('Admin access required', 'danger')
        if current_user.role == 'driver':
            return redirect(url_for('driver.dashboard'))
        elif current_user.role == 'user':
            return redirect(url_for('user.dashboard'))
        return redirect(url_for('auth.login'))

@admin_bp.route('/')
def dashboard():
    """Admin dashboard with statistics"""
    # Get statistics
    total_users = User.query.filter_by(role='user').count()
    total_drivers = Driver.query.count()
    total_rides = Ride.query.count()
    completed_rides = Ride.query.filter_by(status='completed').count()
    cancelled_rides = Ride.query.filter_by(status='cancelled').count()
    pending_rides = Ride.query.filter_by(status='requested').count()
    
    # Earnings
    total_earnings = db.session.query(func.sum(Ride.fare)).filter_by(status='completed').scalar() or 0
    today_earnings = db.session.query(func.sum(Ride.fare)).filter(
        Ride.status == 'completed',
        func.date(Ride.completed_at) == datetime.utcnow().date()
    ).scalar() or 0
    
    # Ratings
    avg_rating = db.session.query(func.avg(Rating.score)).scalar() or 0
    
    # Recent data
    recent_rides = Ride.query.order_by(Ride.created_at.desc()).limit(10).all()
    recent_users = User.query.filter_by(role='user').order_by(User.created_at.desc()).limit(10).all()
    recent_drivers = Driver.query.order_by(Driver.user.has(created_at=User.created_at)).limit(10).all()
    
    # Monthly earnings for chart
    monthly_earnings = db.session.query(
        func.strftime('%Y-%m', Ride.completed_at).label('month'),
        func.sum(Ride.fare).label('total')
    ).filter(
        Ride.status == 'completed',
        Ride.completed_at >= datetime.utcnow() - timedelta(days=365)
    ).group_by('month').order_by('month').all()
    
    return render_template('admin_dashboard.html', 
                         total_users=total_users,
                         total_drivers=total_drivers,
                         total_rides=total_rides,
                         completed_rides=completed_rides,
                         cancelled_rides=cancelled_rides,
                         pending_rides=pending_rides,
                         total_earnings=total_earnings,
                         today_earnings=today_earnings,
                         avg_rating=avg_rating,
                         recent_rides=recent_rides,
                         recent_users=recent_users,
                         recent_drivers=recent_drivers,
                         monthly_earnings=monthly_earnings)

@admin_bp.route('/users')
def users():
    """Manage users"""
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin_users.html', users=users)

@admin_bp.route('/users/<int:user_id>')
def view_user(user_id):
    """View specific user details"""
    user = User.query.get_or_404(user_id)
    rides = Ride.query.filter_by(user_id=user.id).order_by(Ride.created_at.desc()).all()
    wallet = Wallet.query.filter_by(user_id=user.id).first()
    return render_template('admin_user_detail.html', user=user, rides=rides, wallet=wallet)

@admin_bp.route('/users/<int:user_id>/edit', methods=['GET', 'POST'])
def edit_user(user_id):
    """Edit user details"""
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        user.name = request.form.get('name')
        user.phone = request.form.get('phone')
        user.emergency_contact_name = request.form.get('emergency_name')
        user.emergency_contact_phone = request.form.get('emergency_phone')
        
        if request.form.get('role') and user.role != 'admin':
            user.role = request.form.get('role')
        
        db.session.commit()
        flash('User updated successfully', 'success')
        return redirect(url_for('admin.view_user', user_id=user.id))
    
    return render_template('admin_user_edit.html', user=user)

@admin_bp.route('/users/<int:user_id>/delete')
def delete_user(user_id):
    """Delete a user"""
    user = User.query.get_or_404(user_id)
    
    if user.role == 'admin':
        flash('Cannot delete admin user', 'danger')
    else:
        try:
            # Delete related data
            Ride.query.filter_by(user_id=user.id).delete()
            if user.role == 'driver':
                Driver.query.filter_by(user_id=user.id).delete()
            db.session.delete(user)
            db.session.commit()
            flash(f'User {user.name} deleted successfully', 'success')
        except Exception as e:
            db.session.rollback()
            flash(f'Error deleting user: {str(e)}', 'danger')
    
    return redirect(url_for('admin.users'))

@admin_bp.route('/drivers')
def drivers():
    """Manage drivers"""
    drivers = Driver.query.all()
    return render_template('admin_drivers.html', drivers=drivers)

@admin_bp.route('/drivers/<int:driver_id>')
def view_driver(driver_id):
    """View specific driver details"""
    driver = Driver.query.get_or_404(driver_id)
    rides = Ride.query.filter_by(driver_id=driver.id).order_by(Ride.created_at.desc()).all()
    ratings = Rating.query.filter_by(driver_id=driver.id).all()
    return render_template('admin_driver_detail.html', driver=driver, rides=rides, ratings=ratings)

@admin_bp.route('/toggle_driver/<int:driver_id>')
def toggle_driver(driver_id):
    """Toggle driver online/offline status"""
    driver = Driver.query.get_or_404(driver_id)
    driver.is_available = not driver.is_available
    db.session.commit()
    flash(f'Driver {driver.user.name} is now {"online" if driver.is_available else "offline"}', 'success')
    return redirect(url_for('admin.drivers'))

@admin_bp.route('/delete_driver/<int:driver_id>')
def delete_driver(driver_id):
    """Delete a driver"""
    driver = Driver.query.get_or_404(driver_id)
    user = driver.user
    
    try:
        # Delete related data
        Ride.query.filter_by(driver_id=driver.id).update({'driver_id': None})
        Rating.query.filter_by(driver_id=driver.id).delete()
        db.session.delete(driver)
        db.session.delete(user)
        db.session.commit()
        flash('Driver deleted successfully', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting driver: {str(e)}', 'danger')
    
    return redirect(url_for('admin.drivers'))

@admin_bp.route('/rides')
def rides():
    """View all rides"""
    rides = Ride.query.order_by(Ride.created_at.desc()).all()
    return render_template('admin_rides.html', rides=rides)

@admin_bp.route('/rides/<int:ride_id>')
def view_ride(ride_id):
    """View specific ride details"""
    ride = Ride.query.get_or_404(ride_id)
    rating = Rating.query.filter_by(ride_id=ride.id).first()
    return render_template('admin_ride_detail.html', ride=ride, rating=rating)

@admin_bp.route('/cancel_ride/<int:ride_id>')
def cancel_ride(ride_id):
    """Cancel a ride as admin"""
    ride = Ride.query.get_or_404(ride_id)
    
    if ride.status not in ['completed', 'cancelled']:
        ride.status = 'cancelled'
        db.session.commit()
        flash(f'Ride #{ride.id} has been cancelled', 'success')
    else:
        flash('Cannot cancel completed or already cancelled ride', 'warning')
    
    return redirect(url_for('admin.rides'))

@admin_bp.route('/promo_codes')
def promo_codes():
    """Manage promo codes"""
    promos = PromoCode.query.order_by(PromoCode.created_at.desc()).all()
    return render_template('admin_promos.html', promos=promos)

@admin_bp.route('/add_promo', methods=['GET', 'POST'])
def add_promo():
    """Add new promo code"""
    if request.method == 'POST':
        try:
            code = request.form.get('code').upper().strip()
            discount_type = request.form.get('discount_type')
            discount_value = float(request.form.get('discount_value'))
            min_fare = float(request.form.get('min_fare', 0))
            max_discount = float(request.form.get('max_discount', 0)) if discount_type == 'percentage' else None
            usage_limit = int(request.form.get('usage_limit', 100))
            expires_at = datetime.strptime(request.form.get('expires_at'), '%Y-%m-%d')
            
            # Check if code already exists
            if PromoCode.query.filter_by(code=code).first():
                flash('Promo code already exists', 'danger')
                return redirect(url_for('admin.add_promo'))
            
            promo = PromoCode(
                code=code,
                discount_type=discount_type,
                discount_value=discount_value,
                min_fare=min_fare,
                max_discount=max_discount,
                usage_limit=usage_limit,
                used_count=0,
                expires_at=expires_at,
                is_active=True
            )
            db.session.add(promo)
            db.session.commit()
            flash('Promo code added successfully', 'success')
            return redirect(url_for('admin.promo_codes'))
        except Exception as e:
            flash(f'Error adding promo code: {str(e)}', 'danger')
    
    return render_template('admin_add_promo.html')

@admin_bp.route('/promo_codes/<int:promo_id>/toggle')
def toggle_promo(promo_id):
    """Toggle promo code active status"""
    promo = PromoCode.query.get_or_404(promo_id)
    promo.is_active = not promo.is_active
    db.session.commit()
    status = 'activated' if promo.is_active else 'deactivated'
    flash(f'Promo code {promo.code} has been {status}', 'success')
    return redirect(url_for('admin.promo_codes'))

@admin_bp.route('/promo_codes/<int:promo_id>/delete')
def delete_promo(promo_id):
    """Delete promo code"""
    promo = PromoCode.query.get_or_404(promo_id)
    db.session.delete(promo)
    db.session.commit()
    flash(f'Promo code {promo.code} deleted', 'success')
    return redirect(url_for('admin.promo_codes'))

@admin_bp.route('/statistics')
def statistics():
    """Detailed statistics page"""
    # User statistics
    total_users = User.query.filter_by(role='user').count()
    new_users_today = User.query.filter(
        User.role == 'user',
        func.date(User.created_at) == datetime.utcnow().date()
    ).count()
    
    # Ride statistics
    rides_by_status = db.session.query(
        Ride.status,
        func.count(Ride.id).label('count')
    ).group_by(Ride.status).all()
    
    # Daily rides for last 30 days
    daily_rides = db.session.query(
        func.date(Ride.created_at).label('date'),
        func.count(Ride.id).label('count')
    ).filter(
        Ride.created_at >= datetime.utcnow() - timedelta(days=30)
    ).group_by(func.date(Ride.created_at)).order_by('date').all()
    
    # Revenue by vehicle type
    revenue_by_vehicle = db.session.query(
        Ride.vehicle_type,
        func.sum(Ride.fare).label('total')
    ).filter_by(status='completed').group_by(Ride.vehicle_type).all()
    
    # Top drivers by rides
    top_drivers = db.session.query(
        Driver,
        func.count(Ride.id).label('ride_count')
    ).join(Ride).filter(Ride.status == 'completed').group_by(Driver.id).order_by(func.count(Ride.id).desc()).limit(10).all()
    
    return render_template('admin_statistics.html',
                         total_users=total_users,
                         new_users_today=new_users_today,
                         rides_by_status=rides_by_status,
                         daily_rides=daily_rides,
                         revenue_by_vehicle=revenue_by_vehicle,
                         top_drivers=top_drivers)

@admin_bp.route('/api/stats')
def api_stats():
    """API endpoint for dashboard statistics"""
    stats = {
        'total_users': User.query.filter_by(role='user').count(),
        'total_drivers': Driver.query.count(),
        'total_rides': Ride.query.count(),
        'completed_rides': Ride.query.filter_by(status='completed').count(),
        'total_earnings': float(db.session.query(func.sum(Ride.fare)).filter_by(status='completed').scalar() or 0),
        'avg_rating': float(db.session.query(func.avg(Rating.score)).scalar() or 0)
    }
    return jsonify(stats)

@admin_bp.route('/system_settings', methods=['GET', 'POST'])
def system_settings():
    """System settings page"""
    if request.method == 'POST':
        # Save settings (you can implement settings in a Config model)
        flash('Settings saved successfully', 'success')
        return redirect(url_for('admin.system_settings'))
    
    return render_template('admin_settings.html')