import sys
import os
sys.path.append(os.path.dirname(__file__))

from sqlmodel import SQLModel, Session, select
from pwdlib import PasswordHash
from database import engine
from models import (
    User, Driver, DriverApplication, Vehicle, Ride,
    OTPRequest, RegistrationOTP, RideOTP, RideLocation, RideStatusHistory,
    FareConfiguration, EmergencyContact, EmergencyEvent, TripGuardianEvent,
    VerificationRecord, Payment, RazorpayOrder, Rating,
    Tribe, TribeMember, CommunityPost, CommunityComment, CommunityLike,
    DrivingLesson, LessonProgress, SheFixArticle, AuditLog, Notification
)

password_hash = PasswordHash.recommended()

def init_db():
    print("Creating all tables in PostgreSQL...")
    SQLModel.metadata.create_all(engine)
    print("Tables created successfully!")

    with Session(engine) as session:
        # 1. Seed Fare Configurations
        existing_fares = session.exec(select(FareConfiguration)).all()
        if not existing_fares:
            print("Seeding fare configurations...")
            fares = [
                FareConfiguration(vehicle_type="bike", base_fare=15.0, rate_per_km=8.0, rate_per_minute=1.0, minimum_fare=25.0, service_fee=0.0, surge_multiplier=1.0),
                FareConfiguration(vehicle_type="auto", base_fare=20.0, rate_per_km=10.0, rate_per_minute=1.0, minimum_fare=30.0, service_fee=0.0, surge_multiplier=1.0),
                FareConfiguration(vehicle_type="car", base_fare=30.0, rate_per_km=14.0, rate_per_minute=1.5, minimum_fare=50.0, service_fee=0.0, surge_multiplier=1.0),
            ]
            session.add_all(fares)
            session.commit()

        # 2. Seed Default Admin, Rider, Driver if not present
        admin_email = "admin@sheride.app"
        admin_user = session.exec(select(User).where(User.email == admin_email)).first()
        if not admin_user:
            print("Seeding admin user...")
            admin_user = User(
                full_name="SheRide Chief Administrator",
                email=admin_email,
                phone="+919876543210",
                password_hash=password_hash.hash("AdminSecurePass!123"),
                role="admin",
                is_verified=True,
            )
            session.add(admin_user)
            session.commit()
            session.refresh(admin_user)

        rider_email = "ananya.rider@sheride.app"
        rider_user = session.exec(select(User).where(User.email == rider_email)).first()
        if not rider_user:
            print("Seeding demo rider...")
            rider_user = User(
                full_name="Ananya Sharma",
                email=rider_email,
                phone="+919876543211",
                password_hash=password_hash.hash("RiderPass123!456"),
                role="rider",
                is_verified=True,
                emergency_contact_phone="+919876543210",
            )
            session.add(rider_user)
            session.commit()
            session.refresh(rider_user)

        driver_email = "priya.driver@sheride.app"
        driver_user = session.exec(select(User).where(User.email == driver_email)).first()
        if not driver_user:
            print("Seeding demo driver...")
            driver_user = User(
                full_name="Priya Patel",
                email=driver_email,
                phone="+919876543212",
                password_hash=password_hash.hash("DriverPass123!456"),
                role="driver",
                is_verified=True,
            )
            session.add(driver_user)
            session.commit()
            session.refresh(driver_user)

            driver_record = Driver(
                user_id=driver_user.id,
                vehicle_type="auto",
                vehicle_number="KA-01-EQ-4421",
                approved=True,
                is_online=True,
                current_latitude=12.9716,
                current_longitude=77.5946,
                rating_average=4.95,
                total_rides=128,
            )
            session.add(driver_record)
            session.commit()
            session.refresh(driver_record)

            vehicle_record = Vehicle(
                driver_id=driver_record.id,
                vehicle_type="auto",
                registration_number="KA-01-EQ-4421",
                model="Bajaj RE Electric",
                color="Pink & Teal",
            )
            session.add(vehicle_record)
            session.commit()

        # 3. Seed Driving Lessons
        existing_lessons = session.exec(select(DrivingLesson)).all()
        if not existing_lessons:
            print("Seeding driving lessons...")
            lessons = [
                DrivingLesson(
                    title="Essential Traffic Signs & Road Markings",
                    category="Traffic Signs",
                    description="Understand mandatory, cautionary, and informatory road signs across India.",
                    duration_minutes=15,
                    content_markdown="""# Traffic Signs Masterclass
### 1. Mandatory Signs (Circular)
- **Stop**: Octagonal red sign. Vehicle must come to a complete halt before the stop line.
- **Give Way**: Inverted triangle. Yield to traffic on the main road.
- **Speed Limits**: Red circular border with speed number inside.

### 2. Cautionary / Warning Signs (Triangular)
- Pedestrian crossing ahead.
- Sharp right/left hair-pin bends.
- School zone ahead.

### 3. Informatory Signs (Rectangular)
- Blue signs pointing towards fuel stations, hospitals, and parking bays.
""",
                    quiz_json='[{"question":"What shape is a mandatory Stop sign?","options":["Circle","Triangle","Octagon","Rectangle"],"correct":2}]',
                    order_index=1,
                ),
                DrivingLesson(
                    title="Night Driving Safety & Defensive Techniques",
                    category="Night Safety",
                    description="Techniques for maintaining visibility and managing high-beam glares safely.",
                    duration_minutes=20,
                    content_markdown="""# Night Driving Protocols
1. **Low Beam in City Limits**: Always use low-beam headlights on illuminated urban corridors to prevent blinding pedestrians and oncoming drivers.
2. **Managing Oncoming High Beams**: If an oncoming vehicle refuses to dip lights, look slightly down toward the white edge line on the left side of your lane.
3. **Emergency Stopping**: Always activate hazard warning flashers and place emergency triangle reflectors 30 meters behind your vehicle.
""",
                    quiz_json='[{"question":"Where should you look if an oncoming vehicle does not dip high beams?","options":["Directly at the light","Towards the left road boundary line","Close your eyes","Look up at the mirror"],"correct":1}]',
                    order_index=2,
                ),
                DrivingLesson(
                    title="Handling Heavy Traffic & Clutch Control in Autos/Cars",
                    category="City Driving",
                    description="Smooth gear shifts, half-clutch control, and maintaining a 3-second safety envelope.",
                    duration_minutes=25,
                    content_markdown="""# City Traffic Mastery
- Maintain a minimum 3-second distance behind the preceding vehicle.
- Never ride the clutch pedal on inclines; employ handbrake starts.
- Always check blind spots before initiating lane changes.
""",
                    quiz_json='[{"question":"What is the recommended safe following distance in normal traffic?","options":["1 second","3 seconds","10 seconds","0.5 seconds"],"correct":1}]',
                    order_index=3,
                ),
            ]
            session.add_all(lessons)
            session.commit()

        # 4. Seed SheFix Troubleshooting Guides
        existing_articles = session.exec(select(SheFixArticle)).all()
        if not existing_articles:
            print("Seeding SheFix articles...")
            articles = [
                SheFixArticle(
                    title="How to Safely Handle a Flat Tyre or Puncture",
                    category="Tyres",
                    summary="Step-by-step instructions for parking safely, using wheel wedges, and changing to the spare tyre.",
                    content_markdown="""# Flat Tyre Emergency Guide
> **Safety First**: Never attempt a tyre change on a highway lane or steep slope. Pull completely onto the firm shoulder or service road.

### Step 1: Secure the Vehicle
- Engage the emergency handbrake firmly.
- Turn on your 4-way hazard hazard lights.
- Place wheel chocks on the opposite diagonal tyre.

### Step 2: Loosen Lug Nuts
- Slightly loosen the wheel nuts counter-clockwise *before* raising the jack. Do not remove them yet.

### Step 3: Position the Jack
- Locate the reinforced metal jacking point under the vehicle frame nearest to the flat tyre.
- Raise until the flat tyre clears the ground by approximately 5 cm.

### Step 4: Swap and Fasten
- Remove nuts, swap in the spare tyre, finger-tighten nuts in a diagonal star pattern.
- Lower vehicle to ground and fully torque nuts.
""",
                    priority_order=1,
                ),
                SheFixArticle(
                    title="Jump-Starting a Dead Battery Safely",
                    category="Battery",
                    summary="Correct cable sequence (+ to +, - to ground) to avoid damaging sensitive electronic control units.",
                    content_markdown="""# Battery Jump-Start Protocol
Follow this exact cable connection order to prevent electrical arcs:

1. **RED Clamp**: Connect to Dead Battery (+) Positive terminal.
2. **RED Clamp (other end)**: Connect to Good Battery (+) Positive terminal.
3. **BLACK Clamp**: Connect to Good Battery (-) Negative terminal.
4. **BLACK Clamp (other end)**: Connect to an unpainted metal frame bolt on the stalled car (Chassis Ground).
5. Start the running vehicle, wait 3 minutes, then start the stalled vehicle.
6. Disconnect in the reverse sequence.
""",
                    priority_order=2,
                ),
                SheFixArticle(
                    title="Engine Overheating: What to Do Immediately",
                    category="Emergency Checklist",
                    summary="How to prevent catastrophic engine block damage when the temperature gauge rises.",
                    content_markdown="""# Overheating Response Procedure
> **CRITICAL WARNING**: NEVER twist or remove the radiator pressure cap while the engine is hot. Boiling pressurised coolant can cause severe burn injuries!

1. Safely pull over and turn off the engine immediately.
2. Pop the hood release lever, but let the engine cool for at least 25 minutes before lifting the hood.
3. Check coolant expansion reservoir level once cool. If empty, top up with clean drinking water or 50/50 coolant mix.
4. Check for snapped serpentine fan belts or visible hose leaks.
""",
                    priority_order=3,
                ),
                SheFixArticle(
                    title="Pre-Ride Vehicle Safety Inspection Checklist",
                    category="Routine Care",
                    summary="A 2-minute daily check for brakes, tyre tread, horn, indicators, and fluid levels.",
                    content_markdown="""# The 2-Minute Pre-Ride Circle Check
- **T - Tyres**: Inspect tread depth and inflation pressure. Look for embedded nails.
- **L - Lights**: Check low-beam, high-beam, brake lights, and turn signals.
- **O - Oils & Fluids**: Check engine oil level dipstick and brake reservoir fluid level.
- **C - Controls**: Test clutch play, throttle snap-back, and front/rear brake bite.
""",
                    priority_order=4,
                ),
            ]
            session.add_all(articles)
            session.commit()

        # 5. Seed Tribes & Sample Community Post
        existing_tribes = session.exec(select(Tribe)).all()
        if not existing_tribes and admin_user:
            print("Seeding Ride Tribes...")
            tribe1 = Tribe(
                name="Bangalore Safe Night Riders",
                description="Community of women commuters coordinating group travel and sharing real-time route safety alerts.",
                category="Night Commute",
                creator_id=admin_user.id,
                members_count=24,
            )
            tribe2 = Tribe(
                name="Women Two-Wheeler Enthusiasts",
                description="For beginner and intermediate bike & scooter riders sharing maintenance and route guidance.",
                category="Skill Sharing",
                creator_id=admin_user.id,
                members_count=48,
            )
            session.add(tribe1)
            session.add(tribe2)
            session.commit()
            session.refresh(tribe1)

            post = CommunityPost(
                user_id=admin_user.id,
                tribe_id=tribe1.id,
                title="Well-lit corridors around Outer Ring Road",
                content="The tech corridor between Bellandur and Marathahalli has active PCR patrols and dedicated streetlights functioning 24/7. Use service lanes with caution near metro construction.",
                category="Safety Tip",
                likes_count=12,
                comments_count=2,
            )
            session.add(post)
            session.commit()

    print("PostgreSQL database initialization and seeding completed successfully!")

if __name__ == "__main__":
    init_db()
