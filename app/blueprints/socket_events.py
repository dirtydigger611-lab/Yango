from flask_socketio import SocketIO, emit, join_room, leave_room
from flask import request
from app import db
from app.models import Driver, Ride
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize SocketIO instance
socketio = SocketIO()

def init_socketio(app):
    """Initialize SocketIO with the Flask app"""
    socketio.init_app(app, cors_allowed_origins="*", logger=True, engineio_logger=True)
    logger.info("SocketIO initialized successfully")

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    logger.info(f"Client connected: {request.sid}")
    emit('connected', {'message': 'Connected to Yango server', 'sid': request.sid})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    logger.info(f"Client disconnected: {request.sid}")

@socketio.on('driver_location')
def handle_driver_location(data):
    """Handle driver location updates"""
    try:
        driver_id = data.get('driver_id')
        lat = data.get('lat')
        lng = data.get('lng')
        
        if not all([driver_id, lat, lng]):
            logger.warning(f"Invalid location data from driver {driver_id}: {data}")
            emit('error', {'message': 'Invalid location data'}, room=request.sid)
            return
        
        # Update driver location in database
        driver = Driver.query.get(driver_id)
        if driver:
            driver.current_lat = lat
            driver.current_lng = lng
            db.session.commit()
            logger.debug(f"Driver {driver_id} location updated: ({lat}, {lng})")
            
            # Find active ride for this driver
            active_ride = Ride.query.filter_by(
                driver_id=driver_id, 
                status='in_progress'
            ).first()
            
            if active_ride:
                # Emit to the user tracking this ride
                room = f"ride_{active_ride.id}"
                emit('driver_moved', {
                    'driver_id': driver_id,
                    'lat': lat, 
                    'lng': lng,
                    'ride_id': active_ride.id
                }, room=room, skip_sid=request.sid)
                logger.info(f"Broadcast driver {driver_id} location to room {room}")
        else:
            logger.warning(f"Driver {driver_id} not found")
            emit('error', {'message': 'Driver not found'}, room=request.sid)
            
    except Exception as e:
        logger.error(f"Error in driver_location: {str(e)}")
        emit('error', {'message': 'Internal server error'}, room=request.sid)

@socketio.on('join_ride_tracking')
def on_join(data):
    """User joins a ride tracking room"""
    try:
        ride_id = data.get('ride_id')
        if not ride_id:
            emit('error', {'message': 'Missing ride_id'}, room=request.sid)
            return
        
        room = f"ride_{ride_id}"
        join_room(room)
        logger.info(f"Client {request.sid} joined room {room}")
        
        # Send current driver location if available
        ride = Ride.query.get(ride_id)
        if ride and ride.driver_id:
            driver = Driver.query.get(ride.driver_id)
            if driver and driver.current_lat and driver.current_lng:
                emit('current_location', {
                    'driver_id': driver.id,
                    'lat': driver.current_lat,
                    'lng': driver.current_lng,
                    'ride_id': ride_id
                }, room=request.sid)
        
        emit('joined', {'ride_id': ride_id, 'message': f'Joined tracking for ride {ride_id}'}, room=request.sid)
    except Exception as e:
        logger.error(f"Error in join_ride_tracking: {str(e)}")
        emit('error', {'message': 'Failed to join room'}, room=request.sid)

@socketio.on('leave_ride_tracking')
def on_leave(data):
    """User leaves a ride tracking room"""
    try:
        ride_id = data.get('ride_id')
        if not ride_id:
            emit('error', {'message': 'Missing ride_id'}, room=request.sid)
            return
        
        room = f"ride_{ride_id}"
        leave_room(room)
        logger.info(f"Client {request.sid} left room {room}")
        emit('left', {'ride_id': ride_id, 'message': f'Left tracking for ride {ride_id}'}, room=request.sid)
    except Exception as e:
        logger.error(f"Error in leave_ride_tracking: {str(e)}")
        emit('error', {'message': 'Failed to leave room'}, room=request.sid)

@socketio.on('driver_status_change')
def handle_driver_status(data):
    """Handle driver online/offline status change"""
    try:
        driver_id = data.get('driver_id')
        is_available = data.get('is_available')
        
        if not driver_id:
            emit('error', {'message': 'Missing driver_id'}, room=request.sid)
            return
        
        driver = Driver.query.get(driver_id)
        if driver:
            driver.is_available = is_available
            db.session.commit()
            logger.info(f"Driver {driver_id} status changed to {'online' if is_available else 'offline'}")
            
            # Broadcast to all clients (optional)
            emit('driver_status_updated', {
                'driver_id': driver_id,
                'is_available': is_available
            }, broadcast=True, include_self=False)
            
            emit('status_updated', {'success': True, 'is_available': is_available}, room=request.sid)
        else:
            emit('error', {'message': 'Driver not found'}, room=request.sid)
    except Exception as e:
        logger.error(f"Error in driver_status_change: {str(e)}")
        emit('error', {'message': 'Internal server error'}, room=request.sid)

@socketio.on('ride_request')
def handle_ride_request(data):
    """Handle new ride request and notify nearby drivers"""
    try:
        ride_id = data.get('ride_id')
        pickup_lat = data.get('pickup_lat')
        pickup_lng = data.get('pickup_lng')
        
        if not all([ride_id, pickup_lat, pickup_lng]):
            emit('error', {'message': 'Invalid ride request data'}, room=request.sid)
            return
        
        # Find nearby available drivers (within 5 km)
        from geopy.distance import geodesic
        nearby_drivers = []
        drivers = Driver.query.filter_by(is_available=True).all()
        
        for driver in drivers:
            if driver.current_lat and driver.current_lng:
                distance = geodesic(
                    (pickup_lat, pickup_lng), 
                    (driver.current_lat, driver.current_lng)
                ).kilometers
                if distance <= 5:
                    nearby_drivers.append({
                        'driver_id': driver.id,
                        'distance': round(distance, 2)
                    })
        
        # Notify nearby drivers
        for d in nearby_drivers:
            emit('new_ride_request', {
                'ride_id': ride_id,
                'pickup_lat': pickup_lat,
                'pickup_lng': pickup_lng,
                'distance': d['distance']
            }, room=f"driver_{d['driver_id']}")
        
        logger.info(f"Ride request {ride_id} sent to {len(nearby_drivers)} nearby drivers")
        emit('ride_request_sent', {'success': True, 'drivers_notified': len(nearby_drivers)}, room=request.sid)
        
    except Exception as e:
        logger.error(f"Error in ride_request: {str(e)}")
        emit('error', {'message': 'Failed to process ride request'}, room=request.sid)

@socketio.on('driver_accept_ride')
def handle_driver_accept(data):
    """Handle driver accepting a ride"""
    try:
        ride_id = data.get('ride_id')
        driver_id = data.get('driver_id')
        
        if not all([ride_id, driver_id]):
            emit('error', {'message': 'Missing ride_id or driver_id'}, room=request.sid)
            return
        
        ride = Ride.query.get(ride_id)
        if ride and ride.status == 'requested':
            ride.driver_id = driver_id
            ride.status = 'accepted'
            db.session.commit()
            
            # Notify the user who requested the ride
            emit('ride_accepted', {
                'ride_id': ride_id,
                'driver_id': driver_id,
                'message': 'A driver has accepted your ride'
            }, room=f"user_{ride.user_id}")
            
            logger.info(f"Driver {driver_id} accepted ride {ride_id}")
            emit('accept_success', {'success': True}, room=request.sid)
        else:
            emit('accept_failed', {'message': 'Ride no longer available'}, room=request.sid)
    except Exception as e:
        logger.error(f"Error in driver_accept_ride: {str(e)}")
        emit('error', {'message': 'Failed to accept ride'}, room=request.sid)

@socketio.on('ride_cancelled')
def handle_ride_cancelled(data):
    """Handle ride cancellation by user or driver"""
    try:
        ride_id = data.get('ride_id')
        cancelled_by = data.get('cancelled_by')  # 'user' or 'driver'
        
        if not ride_id:
            emit('error', {'message': 'Missing ride_id'}, room=request.sid)
            return
        
        ride = Ride.query.get(ride_id)
        if ride and ride.status not in ['completed', 'cancelled']:
            ride.status = 'cancelled'
            db.session.commit()
            
            # Notify the other party
            if cancelled_by == 'user' and ride.driver_id:
                emit('ride_cancelled_by_user', {
                    'ride_id': ride_id,
                    'message': 'User cancelled the ride'
                }, room=f"driver_{ride.driver_id}")
            elif cancelled_by == 'driver':
                emit('ride_cancelled_by_driver', {
                    'ride_id': ride_id,
                    'message': 'Driver cancelled the ride'
                }, room=f"user_{ride.user_id}")
            
            logger.info(f"Ride {ride_id} cancelled by {cancelled_by}")
            emit('cancelled_success', {'success': True}, room=request.sid)
    except Exception as e:
        logger.error(f"Error in ride_cancelled: {str(e)}")
        emit('error', {'message': 'Failed to cancel ride'}, room=request.sid)