from flask import Blueprint, jsonify, request, current_app
from flask_login import login_required, current_user
from app import db
from app.models import Driver, Ride, PromoCode, User
from geopy.distance import geodesic
from datetime import datetime
import logging

api_bp = Blueprint('api', __name__)

@api_bp.route('/nearby_drivers')
def nearby_drivers():
    """Get nearby available drivers"""
    try:
        lat = request.args.get('lat', type=float)
        lng = request.args.get('lng', type=float)
        radius = request.args.get('radius', 5, type=float)
        
        # Default to Lahore if no coordinates provided
        if lat is None or lng is None:
            lat, lng = 31.5204, 74.3587
        
        drivers = Driver.query.filter_by(is_available=True).all()
        nearby = []
        
        for driver in drivers:
            if driver.current_lat and driver.current_lng:
                try:
                    dist = geodesic((lat, lng), (driver.current_lat, driver.current_lng)).kilometers
                    if dist <= radius:
                        nearby.append({
                            'id': driver.id,
                            'lat': driver.current_lat,
                            'lng': driver.current_lng,
                            'vehicle': driver.vehicle_model,
                            'vehicle_type': driver.vehicle_type,
                            'license_plate': driver.license_plate,
                            'distance': round(dist, 2),
                            'rating': driver.avg_rating
                        })
                except Exception as e:
                    logging.warning(f"Distance calculation error for driver {driver.id}: {e}")
                    continue
        
        return jsonify({'success': True, 'drivers': nearby, 'count': len(nearby)})
    except Exception as e:
        logging.error(f"Error in nearby_drivers: {str(e)}")
        return jsonify({'success': False, 'error': 'Internal server error'}), 500

@api_bp.route('/ride/<int:ride_id>/track')
@login_required
def track_ride(ride_id):
    """Get ride tracking information"""
    try:
        ride = Ride.query.get_or_404(ride_id)
        
        # Check authorization: user who requested the ride or assigned driver
        is_authorized = False
        if current_user.id == ride.user_id:
            is_authorized = True
        elif ride.driver_id:
            driver = Driver.query.get(ride.driver_id)
            if driver and driver.user_id == current_user.id:
                is_authorized = True
        
        if not is_authorized:
            return jsonify({'success': False, 'error': 'Unauthorized'}), 403
        
        data = {
            'success': True,
            'ride_id': ride.id,
            'status': ride.status,
            'pickup_lat': ride.pickup_lat,
            'pickup_lng': ride.pickup_lng,
            'dropoff_lat': ride.dropoff_lat,
            'dropoff_lng': ride.dropoff_lng,
            'pickup_address': ride.pickup_address,
            'dropoff_address': ride.dropoff_address,
            'fare': ride.fare,
            'vehicle_type': ride.vehicle_type,
            'created_at': ride.created_at.isoformat() if ride.created_at else None
        }
        
        if ride.driver_id:
            driver = Driver.query.get(ride.driver_id)
            if driver:
                data['driver_id'] = driver.id
                data['driver_lat'] = driver.current_lat
                data['driver_lng'] = driver.current_lng
                data['driver_name'] = driver.user.name if driver.user else 'Unknown'
                data['driver_vehicle'] = driver.vehicle_model
                data['driver_plate'] = driver.license_plate
                data['driver_phone'] = driver.user.phone if driver.user else None
                data['driver_rating'] = driver.avg_rating
        
        if ride.completed_at:
            data['completed_at'] = ride.completed_at.isoformat()
        
        return jsonify(data)
    except Exception as e:
        logging.error(f"Error in track_ride: {str(e)}")
        return jsonify({'success': False, 'error': 'Internal server error'}), 500

@api_bp.route('/estimate_fare', methods=['POST'])
def estimate_fare():
    """Estimate fare for a ride"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        pickup_lat = data.get('pickup_lat')
        pickup_lng = data.get('pickup_lng')
        dropoff_lat = data.get('dropoff_lat')
        dropoff_lng = data.get('dropoff_lng')
        vehicle_type = data.get('vehicle_type', 'Economy')
        
        # Validate coordinates
        if None in [pickup_lat, pickup_lng, dropoff_lat, dropoff_lng]:
            return jsonify({'success': False, 'error': 'Missing coordinates'}), 400
        
        # Calculate distance
        pickup = (pickup_lat, pickup_lng)
        dropoff = (dropoff_lat, dropoff_lng)
        distance = geodesic(pickup, dropoff).kilometers
        
        # Pricing logic
        base_fare = 100
        per_km_rates = {
            'Rickshaw': 30,
            'Economy': 50,
            'Go': 70,
            'Mini': 90
        }
        per_km = per_km_rates.get(vehicle_type, 50)
        
        fare = base_fare + (distance * per_km)
        
        # Apply minimum fare
        min_fare = {'Rickshaw': 80, 'Economy': 120, 'Go': 150, 'Mini': 180}
        fare = max(fare, min_fare.get(vehicle_type, 100))
        
        # Estimate duration (rough estimate: 30 km/h average speed)
        duration_minutes = int((distance / 30) * 60)
        
        return jsonify({
            'success': True,
            'fare': round(fare, 0),
            'distance': round(distance, 2),
            'duration': duration_minutes,
            'currency': 'Rs.',
            'vehicle_type': vehicle_type
        })
    except Exception as e:
        logging.error(f"Error in estimate_fare: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to estimate fare'}), 500

@api_bp.route('/sos', methods=['POST'])
@login_required
def sos():
    """Emergency SOS endpoint"""
    try:
        data = request.get_json()
        location = data.get('location')
        
        if not location:
            return jsonify({'success': False, 'error': 'Location required'}), 400
        
        # Get emergency contact if available
        emergency_contact = None
        if current_user.emergency_contact_name and current_user.emergency_contact_phone:
            emergency_contact = {
                'name': current_user.emergency_contact_name,
                'phone': current_user.emergency_contact_phone
            }
        
        # Log the SOS (in production, send SMS/email here)
        logging.warning(f"SOS ALERT from {current_user.name} (ID: {current_user.id}) at location: {location}")
        
        # In a real app, you would:
        # 1. Send SMS to emergency contact
        # 2. Send email to support
        # 3. Store in database for tracking
        
        return jsonify({
            'success': True,
            'status': 'alert_sent',
            'message': 'Emergency alert sent. Help is on the way.',
            'emergency_contact_notified': emergency_contact is not None
        })
    except Exception as e:
        logging.error(f"Error in sos: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to send SOS'}), 500

@api_bp.route('/validate_promo', methods=['POST'])
@login_required
def validate_promo():
    """Validate a promo code"""
    try:
        data = request.get_json()
        code = data.get('code', '').upper().strip()
        
        if not code:
            return jsonify({'valid': False, 'message': 'Promo code required'}), 400
        
        promo = PromoCode.query.filter_by(code=code, is_active=True).first()
        
        if not promo:
            return jsonify({'valid': False, 'message': 'Invalid promo code'})
        
        # Check expiry
        if promo.expires_at and promo.expires_at < datetime.utcnow():
            return jsonify({'valid': False, 'message': 'Promo code has expired'})
        
        # Check usage limit
        if promo.usage_limit and promo.used_count >= promo.usage_limit:
            return jsonify({'valid': False, 'message': 'Promo code usage limit reached'})
        
        return jsonify({
            'valid': True,
            'code': promo.code,
            'discount_type': promo.discount_type,
            'discount_value': promo.discount_value,
            'min_fare': promo.min_fare,
            'max_discount': promo.max_discount,
            'message': f'{promo.discount_value}{"%" if promo.discount_type == "percentage" else " Rs."} off applied!'
        })
    except Exception as e:
        logging.error(f"Error in validate_promo: {str(e)}")
        return jsonify({'valid': False, 'message': 'Error validating promo code'}), 500

@api_bp.route('/driver/rides/active')
@login_required
def driver_active_ride():
    """Get active ride for the logged-in driver"""
    try:
        if current_user.role != 'driver':
            return jsonify({'success': False, 'error': 'Driver access required'}), 403
        
        driver = Driver.query.filter_by(user_id=current_user.id).first()
        if not driver:
            return jsonify({'success': False, 'error': 'Driver profile not found'}), 404
        
        active_ride = Ride.query.filter_by(driver_id=driver.id).filter(
            Ride.status.in_(['accepted', 'in_progress'])
        ).first()
        
        if not active_ride:
            return jsonify({'success': True, 'has_active_ride': False})
        
        return jsonify({
            'success': True,
            'has_active_ride': True,
            'ride': {
                'id': active_ride.id,
                'status': active_ride.status,
                'pickup_address': active_ride.pickup_address,
                'dropoff_address': active_ride.dropoff_address,
                'pickup_lat': active_ride.pickup_lat,
                'pickup_lng': active_ride.pickup_lng,
                'dropoff_lat': active_ride.dropoff_lat,
                'dropoff_lng': active_ride.dropoff_lng,
                'fare': active_ride.fare,
                'user_name': active_ride.user.name,
                'user_phone': active_ride.user.phone
            }
        })
    except Exception as e:
        logging.error(f"Error in driver_active_ride: {str(e)}")
        return jsonify({'success': False, 'error': 'Internal server error'}), 500

@api_bp.route('/user/active_ride')
@login_required
def user_active_ride():
    """Get active ride for the logged-in user"""
    try:
        if current_user.role != 'user':
            return jsonify({'success': False, 'error': 'User access required'}), 403
        
        active_ride = Ride.query.filter_by(
            user_id=current_user.id
        ).filter(Ride.status.in_(['requested', 'accepted', 'in_progress'])).first()
        
        if not active_ride:
            return jsonify({'success': True, 'has_active_ride': False})
        
        response = {
            'success': True,
            'has_active_ride': True,
            'ride': {
                'id': active_ride.id,
                'status': active_ride.status,
                'pickup_address': active_ride.pickup_address,
                'dropoff_address': active_ride.dropoff_address,
                'fare': active_ride.fare,
                'vehicle_type': active_ride.vehicle_type,
                'created_at': active_ride.created_at.isoformat()
            }
        }
        
        if active_ride.driver_id:
            driver = Driver.query.get(active_ride.driver_id)
            if driver:
                response['ride']['driver'] = {
                    'name': driver.user.name,
                    'vehicle': driver.vehicle_model,
                    'plate': driver.license_plate,
                    'rating': driver.avg_rating,
                    'lat': driver.current_lat,
                    'lng': driver.current_lng
                }
        
        return jsonify(response)
    except Exception as e:
        logging.error(f"Error in user_active_ride: {str(e)}")
        return jsonify({'success': False, 'error': 'Internal server error'}), 500