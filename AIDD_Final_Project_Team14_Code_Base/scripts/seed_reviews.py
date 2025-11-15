"""
Seed boilerplate reviews for resources

Creates realistic reviews with ratings and comments for existing resources.
"""
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add parent directory to path to import app modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from src import create_app
from src.extensions import db, bcrypt
from src.models.resource import Resource
from src.models.user import User
from src.models.booking import Booking
from src.models.review import Review


# Realistic reviews for each resource
REVIEWS_DATA = {
    "Wells Library – Group Study Room 401": [
        {
            "rating": 5,
            "comment": "Perfect study spot! The whiteboard is huge and the room is super quiet. Booked it for our group project and it was exactly what we needed. Will definitely book again!",
            "host_rating": None,
            "host_comment": None,
        },
        {
            "rating": 4,
            "comment": "Great space for group work. The projector works well and the table fits 6 comfortably. Only downside is it can get a bit warm in the afternoon.",
            "host_rating": None,
            "host_comment": None,
        },
        {
            "rating": 5,
            "comment": "Love this room! Used it for exam prep with my study group. Clean, well-maintained, and the location in Wells is perfect. Highly recommend!",
            "host_rating": None,
            "host_comment": None,
        },
        {
            "rating": 4,
            "comment": "Solid study room. Good lighting and the whiteboard markers are always stocked. The only thing missing is a power outlet near the table.",
            "host_rating": None,
            "host_comment": None,
        },
    ],
    "Luddy Hall – Collaboration Space 2.110": [
        {
            "rating": 5,
            "comment": "Amazing collaboration space! The smart board is fantastic for presentations and the video conferencing setup works flawlessly. Perfect for hybrid meetings.",
            "host_rating": 5,
            "host_comment": "Owner was very responsive and helped us set up the equipment. Great communication!",
        },
        {
            "rating": 4,
            "comment": "Really nice space with modern tech. The flexible seating is great for different group sizes. Only wish it was available on weekends too.",
            "host_rating": 4,
            "host_comment": "Quick approval process and helpful instructions provided.",
        },
        {
            "rating": 5,
            "comment": "Best collaboration space on campus! Used it for our capstone project presentation. The AV equipment is top-notch and the room layout is perfect.",
            "host_rating": 5,
            "host_comment": "Excellent support from the owner. Very accommodating!",
        },
    ],
    "Kelley Graduate Lounge – Project Room A": [
        {
            "rating": 4,
            "comment": "Nice quiet space for focused work. The monitor is helpful for dual-screen setups. Good for solo work or small groups of 2-3.",
            "host_rating": None,
            "host_comment": None,
        },
        {
            "rating": 5,
            "comment": "Perfect for grad students! Used it for thesis writing. Quiet, private, and the location in Kelley is convenient. The whiteboard is a nice touch.",
            "host_rating": None,
            "host_comment": None,
        },
        {
            "rating": 4,
            "comment": "Great room for meetings. The monitor works well for screen sharing. Only complaint is the chairs could be more comfortable for long sessions.",
            "host_rating": None,
            "host_comment": None,
        },
    ],
    "IU Auditorium – Rehearsal Room": [
        {
            "rating": 5,
            "comment": "Perfect for our theater group rehearsal! The piano is in great condition and the mirrors are essential for choreography. The stage lighting adds a professional touch.",
            "host_rating": 5,
            "host_comment": "Owner was very understanding of our rehearsal schedule. Great experience!",
        },
        {
            "rating": 4,
            "comment": "Spacious room with excellent acoustics. The sound system is powerful and clear. Used it for our band practice and it worked great!",
            "host_rating": 4,
            "host_comment": "Quick approval and helpful guidance on equipment usage.",
        },
        {
            "rating": 5,
            "comment": "Best rehearsal space on campus! The room is huge and the equipment is professional-grade. Our dance group loves booking here.",
            "host_rating": 5,
            "host_comment": "Very responsive and accommodating. Highly recommend!",
        },
        {
            "rating": 4,
            "comment": "Great space for large groups. The mirrors and lighting make it perfect for performing arts. Only downside is booking can be competitive.",
            "host_rating": 4,
            "host_comment": "Good communication throughout the booking process.",
        },
    ],
    "SPEA Lab – Computer Lab 101": [
        {
            "rating": 5,
            "comment": "Excellent lab for data analysis! All the specialized software (SPSS, Stata) is installed and up-to-date. The workstations are fast and the printers work well.",
            "host_rating": 5,
            "host_comment": "Owner provided great support and even helped troubleshoot a software issue. Very knowledgeable!",
        },
        {
            "rating": 4,
            "comment": "Great lab for research work. The 30 workstations mean there's usually availability. The projector is useful for group presentations.",
            "host_rating": 4,
            "host_comment": "Approval process was smooth and instructions were clear.",
        },
        {
            "rating": 5,
            "comment": "Perfect for policy analysis projects! Used it for my capstone and the software access was invaluable. Clean, well-maintained, and professional.",
            "host_rating": 5,
            "host_comment": "Very helpful owner who understands research needs. Great resource!",
        },
        {
            "rating": 4,
            "comment": "Solid computer lab. The workstations are reliable and the software selection is comprehensive. Only wish it was open later on weekdays.",
            "host_rating": 4,
            "host_comment": "Good communication and quick approval.",
        },
    ],
}


def update_existing_reviewer_names():
    """Update existing reviews to have unique reviewer names by creating/assigning unique users."""
    reviewer_names = [
        "Alex Johnson", "Sarah Chen", "Michael Rodriguez", "Emily Davis",
        "James Wilson", "Olivia Martinez", "David Thompson", "Sophia Anderson",
        "Ryan Lee", "Emma Brown", "Christopher Taylor", "Isabella Garcia",
        "Nathan Kim", "Maya Patel", "Daniel White", "Grace Liu",
        "Lucas Anderson", "Chloe Taylor", "Ethan Moore", "Lily Wilson"
    ]
    
    all_reviews = Review.query.order_by(Review.review_id).all()
    updated = 0
    used_names = set()
    
    for idx, review in enumerate(all_reviews):
        # Use review_id to ensure unique name assignment per review
        name_index = (review.review_id * 13 + idx * 7) % len(reviewer_names)
        new_name = reviewer_names[name_index]
        
        # If name already used, find next available
        attempts = 0
        while new_name in used_names and attempts < len(reviewer_names):
            name_index = (name_index + 1) % len(reviewer_names)
            new_name = reviewer_names[name_index]
            attempts += 1
        
        # Find or create a user with this name
        existing_user = User.query.filter_by(name=new_name).first()
        
        if existing_user:
            # User with this name exists, use it
            if review.reviewer_id != existing_user.user_id:
                review.reviewer_id = existing_user.user_id
                db.session.add(review)
                updated += 1
        else:
            # Create a new user with this name
            # Use a unique email based on the name
            email_base = new_name.lower().replace(' ', '.')
            email = f"{email_base}@student.iu.edu"
            
            # Ensure email is unique
            email_counter = 1
            while User.query.filter_by(email=email).first():
                email = f"{email_base}{email_counter}@student.iu.edu"
                email_counter += 1
            
            new_user = User(
                name=new_name,
                email=email,
                role="student",
                password_hash=bcrypt.generate_password_hash("temp_password_123").decode("utf-8")
            )
            db.session.add(new_user)
            db.session.flush()  # Get the user_id
            
            review.reviewer_id = new_user.user_id
            db.session.add(review)
            updated += 1
        
        used_names.add(new_name)
    
    if updated > 0:
        db.session.commit()
        print(f"✅ Updated {updated} reviews with unique reviewer names")
    
    return updated


def seed_reviews():
    """Seed reviews for existing resources."""
    created = 0
    skipped = 0
    
    # Get all users to use as reviewers
    all_users = User.query.all()
    if not all_users:
        print("⚠️  No users found. Please create users first.")
        return created, skipped
    
    # Create or get 3 unique reviewers with distinct names
    reviewer_names = ["Alex Johnson", "Sarah Chen", "Michael Rodriguez"]
    reviewers = []
    
    for name in reviewer_names:
        # Check if user with this name exists
        reviewer = User.query.filter_by(name=name).first()
        if not reviewer:
            # Create a new user with this name
            email_base = name.lower().replace(' ', '.')
            email = f"{email_base}@student.iu.edu"
            
            # Ensure email is unique
            email_counter = 1
            while User.query.filter_by(email=email).first():
                email = f"{email_base}{email_counter}@student.iu.edu"
                email_counter += 1
            
            reviewer = User(
                name=name,
                email=email,
                role="student",
                password_hash=bcrypt.generate_password_hash("student123").decode("utf-8")
            )
            db.session.add(reviewer)
            db.session.flush()
        reviewers.append(reviewer)
    
    db.session.commit()
    print(f"✅ Using 3 unique reviewers: {', '.join([r.name for r in reviewers])}\n")
    
    # Get all resources
    all_resources = Resource.query.filter_by(status="published").all()
    
    # Track which reviewer index to use (cycle through the 3 reviewers)
    reviewer_index = 0
    
    for resource in all_resources:
        reviews_for_resource = REVIEWS_DATA.get(resource.title, [])
        
        if not reviews_for_resource:
            continue
        
        # Check if reviews already exist for this resource
        existing_reviews = Review.query.filter_by(resource_id=resource.resource_id).count()
        if existing_reviews >= len(reviews_for_resource):
            print(f"⏭️  Skipping: {resource.title} (already has {existing_reviews} reviews)")
            skipped += len(reviews_for_resource)
            # Still increment reviewer_index to maintain rotation
            reviewer_index = (reviewer_index + len(reviews_for_resource)) % len(reviewers)
            continue
        
        print(f"📝 Creating reviews for: {resource.title}")
        
        # Get resource owner for host ratings
        host_id = resource.owner_id if resource.owner_id else None
        
        for idx, review_data in enumerate(reviews_for_resource):
            # Skip if review already exists
            if existing_reviews > idx:
                continue
            
            # Cycle through the 3 reviewers
            reviewer = reviewers[reviewer_index % len(reviewers)]
            reviewer_index += 1
            
            # Create a placeholder booking for this review
            # Use a past date so the booking is "completed"
            booking_start = datetime.utcnow() - timedelta(days=30 + idx * 7)
            booking_end = booking_start + timedelta(hours=2)
            
            # Check if booking already exists
            existing_booking = Booking.query.filter_by(
                resource_id=resource.resource_id,
                user_id=reviewer.user_id,
                start_time=booking_start
            ).first()
            
            if not existing_booking:
                booking = Booking(
                    resource_id=resource.resource_id,
                    user_id=reviewer.user_id,
                    start_time=booking_start,
                    end_time=booking_end,
                    status="completed",
                    created_at=booking_start - timedelta(days=1),
                )
                db.session.add(booking)
                db.session.flush()  # Get booking_id
            else:
                booking = existing_booking
                booking.status = "completed"
            
            # Create the review
            review = Review(
                booking_id=booking.booking_id,
                resource_id=resource.resource_id,
                reviewer_id=reviewer.user_id,
                rating=review_data["rating"],
                comment=review_data["comment"],
                host_id=host_id if review_data.get("host_rating") else None,
                host_rating=review_data.get("host_rating"),
                host_comment=review_data.get("host_comment"),
                created_at=booking_end + timedelta(hours=1),
            )
            
            db.session.add(review)
            created += 1
            print(f"   ✅ Created review: {review_data['rating']}/5 stars")
    
    db.session.commit()
    return created, skipped


def main():
    """CLI entry point for seeding reviews."""
    app = create_app()
    
    with app.app_context():
        print("🌱 Seeding boilerplate reviews...\n")
        created, skipped = seed_reviews()
        print(f"\n📊 Summary: {created} reviews created, {skipped} skipped")


if __name__ == "__main__":
    main()

