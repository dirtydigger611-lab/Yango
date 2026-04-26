from geopy.distance import geodesic
from app.models import Ride, Driver
from datetime import datetime, timedelta

def get_surge_multiplier(lat, lng, radius=3):
    """Returns surge multiplier (1.0 = normal)"""
    # Count requested rides in last 10 minutes within radius
    time_threshold = datetime.utcnow() - timedelta(minutes=10)
    active_requests = Ride.query.filter(
        Ride.status == 'requested',
        Ride.created_at > time_threshold
    ).all()
    
    nearby_count = 0
    for ride in active_requests:
        dist = geodesic((lat, lng), (ride.pickup_lat, ride.pickup_lng)).kilometers
        if dist <= radius:
            nearby_count += 1
    
    # Surge tiers
    if nearby_count >= 10:
        return 2.5
    elif nearby_count >= 5:
        return 1.8
    elif nearby_count >= 3:
        return 1.4
    else:
        return 1.0