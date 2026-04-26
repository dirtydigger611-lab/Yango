#!/usr/bin/env python
"""
Database Seeder for Yango Pakistan
Run this script to populate the database with sample data
"""

from app import create_app, db
from app.models import User, Driver, Ride, PromoCode, Rating, Wallet, Transaction
from datetime import datetime, timedelta
import random

def seed_database():
    """Seed the database with sample data"""
    
    app = create_app()
    with app.app_context():
        print("🌱 Starting database seeding...")
        
        # Clear existing data (optional - be careful!)
        # Uncomment the lines below to clear existing data before seeding
        # print("🗑️  Clearing existing data...")
        # db.session.query(Transaction).delete()
        # db.session.query(Wallet).delete()
        # db.session.query(Rating).delete()
        # db.session.query(Ride).delete()
        # db.session.query(Driver).delete()
        # db.session.query(PromoCode).delete()
        # db.session.query(User).filter(User.role != 'admin').delete()
        # db.session.commit()
        
        # Create Admin User
        print("👑 Creating admin user...")
        if not User.query.filter_by(email='admin@yango.pk').first():
            admin = User(
                name='Super Admin',
                email='admin@yango.pk',
                phone='03000000000',
                role='admin',
                created_at=datetime.utcnow()
            )
            admin.set_password('admin123')
            db.session.add(admin)
            print("  ✅ Admin user created: admin@yango.pk / admin123")
        else:
            print("  ℹ️  Admin user already exists")
        
        # Create Regular Users
        print("\n👥 Creating regular users...")
        users_data = [
            {'name': 'Ahmed Raza', 'email': 'ahmed@example.com', 'phone': '03001111111'},
            {'name': 'Sana Khan', 'email': 'sana@example.com', 'phone': '03002222222'},
            {'name': 'Usman Ali', 'email': 'usman@example.com', 'phone': '03003333333'},
            {'name': 'Fatima Zahra', 'email': 'fatima@example.com', 'phone': '03004444444'},
            {'name': 'Bilal Ahmed', 'email': 'bilal@example.com', 'phone': '03005555555'},
        ]
        
        created_users = []
        for user_data in users_data:
            if not User.query.filter_by(email=user_data['email']).first():
                user = User(
                    name=user_data['name'],
                    email=user_data['email'],
                    phone=user_data['phone'],
                    role='user',
                    emergency_contact_name='Emergency Contact',
                    emergency_contact_phone='03109999999',
                    created_at=datetime.utcnow()
                )
                user.set_password('user123')
                db.session.add(user)
                db.session.flush()
                created_users.append(user)
                print(f"  ✅ User created: {user_data['email']} / user123")
            else:
                user = User.query.filter_by(email=user_data['email']).first()
                created_users.append(user)
                print(f"  ℹ️  User already exists: {user_data['email']}")
        
        # Create Driver Users
        print("\n🚗 Creating drivers...")
        drivers_data = [
            {
                'name': 'Ali Khan', 'email': 'ali@yango.pk', 'phone': '03001234567',
                'vehicle': 'Toyota Corolla', 'plate': 'LEJ-1234', 'lat': 31.5204, 
                'lng': 74.3587, 'city': 'Lahore', 'vehicle_type': 'Economy'
            },
            {
                'name': 'Sara Ahmed', 'email': 'sara@yango.pk', 'phone': '03007654321',
                'vehicle': 'Honda Civic', 'plate': 'LEJ-5678', 'lat': 31.5497,
                'lng': 74.3436, 'city': 'Lahore', 'vehicle_type': 'Go'
            },
            {
                'name': 'Bilal Riaz', 'email': 'bilal@yango.pk', 'phone': '03111234567',
                'vehicle': 'Suzuki Swift', 'plate': 'ISB-9012', 'lat': 33.6844,
                'lng': 73.0479, 'city': 'Islamabad', 'vehicle_type': 'Economy'
            },
            {
                'name': 'Hamza Ali', 'email': 'hamza@yango.pk', 'phone': '03121234567',
                'vehicle': 'Toyota Yaris', 'plate': 'KHI-3456', 'lat': 24.8607,
                'lng': 67.0011, 'city': 'Karachi', 'vehicle_type': 'Go'
            },
            {
                'name': 'Zain Malik', 'email': 'zain@yango.pk', 'phone': '03131234567',
                'vehicle': 'Honda City', 'plate': 'LHR-7890', 'lat': 31.5204,
                'lng': 74.3587, 'city': 'Lahore', 'vehicle_type': 'Mini'
            }
        ]
        
        created_drivers = []
        for driver_data in drivers_data:
            if not User.query.filter_by(email=driver_data['email']).first():
                user = User(
                    name=driver_data['name'],
                    email=driver_data['email'],
                    phone=driver_data['phone'],
                    role='driver',
                    created_at=datetime.utcnow()
                )
                user.set_password('driver123')
                db.session.add(user)
                db.session.flush()
                
                driver = Driver(
                    user_id=user.id,
                    vehicle_type=driver_data['vehicle_type'],
                    vehicle_model=driver_data['vehicle'],
                    license_plate=driver_data['plate'],
                    current_lat=driver_data['lat'],
                    current_lng=driver_data['lng'],
                    city=driver_data['city'],
                    is_available=True,
                    total_ratings=0,
                    rating_sum=0
                )
                db.session.add(driver)
                db.session.flush()
                created_drivers.append(driver)
                print(f"  ✅ Driver created: {driver_data['email']} / driver123")
            else:
                user = User.query.filter_by(email=driver_data['email']).first()
                driver = Driver.query.filter_by(user_id=user.id).first()
                if driver:
                    created_drivers.append(driver)
                print(f"  ℹ️  Driver already exists: {driver_data['email']}")
        
        # Create Promo Codes
        print("\n🎫 Creating promo codes...")
        promos_data = [
            {
                'code': 'WELCOME50',
                'discount_type': 'percentage',
                'discount_value': 20,
                'min_fare': 200,
                'max_discount': 150,
                'usage_limit': 100,
                'expires_days': 30,
                'is_active': True
            },
            {
                'code': 'FIRSTRIDE',
                'discount_type': 'fixed',
                'discount_value': 100,
                'min_fare': 300,
                'max_discount': None,
                'usage_limit': 50,
                'expires_days': 60,
                'is_active': True
            },
            {
                'code': 'SAVE20',
                'discount_type': 'percentage',
                'discount_value': 15,
                'min_fare': 400,
                'max_discount': 200,
                'usage_limit': 200,
                'expires_days': 90,
                'is_active': True
            },
            {
                'code': 'WEEKEND50',
                'discount_type': 'fixed',
                'discount_value': 50,
                'min_fare': 150,
                'max_discount': None,
                'usage_limit': 500,
                'expires_days': 7,
                'is_active': True
            }
        ]
        
        for promo_data in promos_data:
            if not PromoCode.query.filter_by(code=promo_data['code']).first():
                promo = PromoCode(
                    code=promo_data['code'],
                    discount_type=promo_data['discount_type'],
                    discount_value=promo_data['discount_value'],
                    min_fare=promo_data['min_fare'],
                    max_discount=promo_data['max_discount'],
                    usage_limit=promo_data['usage_limit'],
                    used_count=0,
                    expires_at=datetime.utcnow() + timedelta(days=promo_data['expires_days']),
                    is_active=promo_data['is_active']
                )
                db.session.add(promo)
                print(f"  ✅ Promo code created: {promo_data['code']}")
            else:
                print(f"  ℹ️  Promo code already exists: {promo_data['code']}")
        
        # Create Sample Rides
        print("\n🚕 Creating sample rides...")
        
        ride_statuses = ['completed', 'completed', 'completed', 'cancelled', 'requested', 'accepted']
        vehicle_types = ['Rickshaw', 'Economy', 'Go', 'Mini']
        cities_coords = {
            'Lahore': {'pickup': (31.5204, 74.3587), 'dropoff': (31.5497, 74.3436)},
            'Islamabad': {'pickup': (33.6844, 73.0479), 'dropoff': (33.6917, 73.0568)},
            'Karachi': {'pickup': (24.8607, 67.0011), 'dropoff': (24.8915, 67.0285)}
        }
        
        ride_count = 0
        for i in range(30):  # Create 30 sample rides
            user = random.choice(created_users) if created_users else None
            driver = random.choice(created_drivers) if created_drivers and i < 25 else None
            
            if not user:
                continue
            
            city = random.choice(['Lahore', 'Islamabad', 'Karachi'])
            coords = cities_coords[city]
            
            # Generate random date within last 30 days
            days_ago = random.randint(0, 30)
            hours_ago = random.randint(0, 23)
            created_at = datetime.utcnow() - timedelta(days=days_ago, hours=hours_ago)
            
            status = random.choice(ride_statuses)
            if status == 'cancelled' and driver:
                driver = None
            elif status == 'requested' or status == 'accepted':
                driver = None if status == 'requested' else driver
            
            # Calculate fare based on distance
            fare = random.randint(150, 800)
            
            ride = Ride(
                user_id=user.id,
                driver_id=driver.id if driver else None,
                pickup_lat=coords['pickup'][0] + random.uniform(-0.05, 0.05),
                pickup_lng=coords['pickup'][1] + random.uniform(-0.05, 0.05),
                dropoff_lat=coords['dropoff'][0] + random.uniform(-0.05, 0.05),
                dropoff_lng=coords['dropoff'][1] + random.uniform(-0.05, 0.05),
                pickup_address=f"{city} Main Road, Near {random.choice(['Mall', 'Hospital', 'University', 'Park'])}",
                dropoff_address=f"{city} {random.choice(['Defence', 'Gulberg', 'DHA', 'F-10'])} Sector",
                vehicle_type=random.choice(vehicle_types),
                fare=fare,
                final_fare=fare,
                status=status,
                payment_method=random.choice(['cash', 'card', 'wallet']),
                created_at=created_at,
                completed_at=created_at + timedelta(minutes=random.randint(15, 45)) if status == 'completed' else None
            )
            db.session.add(ride)
            db.session.flush()
            ride_count += 1
            
            # Add ratings for completed rides
            if status == 'completed' and driver:
                rating = Rating(
                    ride_id=ride.id,
                    driver_id=driver.id,
                    user_id=user.id,
                    score=random.randint(3, 5),
                    comment=random.choice([
                        'Great ride!', 'On time, clean car', 'Excellent service',
                        'Good driver', 'Very professional', 'Smooth ride'
                    ]),
                    created_at=created_at + timedelta(minutes=random.randint(30, 60))
                )
                db.session.add(rating)
                
                # Update driver rating
                driver.total_ratings += 1
                driver.rating_sum += rating.score
        
        print(f"  ✅ Created {ride_count} sample rides")
        
        # Create Wallets for users
        print("\n💰 Creating wallets...")
        for user in User.query.filter_by(role='user').all():
            if not Wallet.query.filter_by(user_id=user.id).first():
                wallet = Wallet(
                    user_id=user.id,
                    balance=random.randint(500, 5000),
                    updated_at=datetime.utcnow()
                )
                db.session.add(wallet)
                print(f"  ✅ Wallet created for {user.name} with Rs.{wallet.balance}")
        
        # Commit all changes
        db.session.commit()
        
        # Print Summary
        print("\n" + "="*50)
        print("📊 DATABASE SEEDING COMPLETE!")
        print("="*50)
        print(f"👑 Admin Users: {User.query.filter_by(role='admin').count()}")
        print(f"👥 Regular Users: {User.query.filter_by(role='user').count()}")
        print(f"🚗 Drivers: {Driver.query.count()}")
        print(f"🚕 Rides: {Ride.query.count()}")
        print(f"⭐ Ratings: {Rating.query.count()}")
        print(f"🎫 Promo Codes: {PromoCode.query.count()}")
        print(f"💰 Wallets: {Wallet.query.count()}")
        print("="*50)
        
        # Print login credentials
        print("\n🔑 LOGIN CREDENTIALS:")
        print("-" * 30)
        print("Admin:")
        print("  Email: admin@yango.pk")
        print("  Password: admin123")
        print("\nDrivers:")
        for driver in created_drivers:
            print(f"  {driver.user.email} / driver123")
        print("\nUsers:")
        for user in created_users[:3]:  # Show first 3 users
            print(f"  {user.email} / user123")
        print("\n💡 Tip: Use these credentials to test the application")
        print("="*50)

def clear_database():
    """Clear all data from database (use with caution!)"""
    app = create_app()
    with app.app_context():
        print("⚠️  WARNING: This will delete ALL data from the database!")
        confirm = input("Type 'yes' to confirm: ")
        
        if confirm.lower() == 'yes':
            print("🗑️  Clearing database...")
            db.session.query(Transaction).delete()
            db.session.query(Wallet).delete()
            db.session.query(Rating).delete()
            db.session.query(Ride).delete()
            db.session.query(Driver).delete()
            db.session.query(PromoCode).delete()
            db.session.query(User).delete()
            db.session.commit()
            print("✅ Database cleared successfully!")
        else:
            print("❌ Operation cancelled")

if __name__ == '__main__':
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == 'clear':
        clear_database()
    else:
        seed_database()