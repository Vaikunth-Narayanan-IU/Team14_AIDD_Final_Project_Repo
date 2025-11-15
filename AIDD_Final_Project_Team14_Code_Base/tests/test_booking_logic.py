"""
Tests for booking logic, conflict detection, and workflow.
"""
import pytest
from datetime import datetime, timedelta
from src import create_app
from src.extensions import db
from src.models.user import User
from src.models.resource import Resource
from src.models.booking import Booking
from src.models.review import Review
from src.services.booking_service import can_book, create_booking_with_workflow
from src.services.rating_service import (
    get_average_host_rating,
    build_host_rating_map,
    build_resource_rating_map,
)
from src.data_access.bookings_dal import overlapping_bookings_for_resource


@pytest.fixture
def app():
    """Create test app with test database."""
    app = create_app("config.DevConfig")
    app.config["TESTING"] = True
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture
def test_user(app):
    """Create a test user."""
    with app.app_context():
        user = User(
            name="Test User",
            email="test@iu.edu",
            password_hash="hashed",
            role="student",
        )
        db.session.add(user)
        db.session.commit()
        db.session.refresh(user)
        return user


@pytest.fixture
def test_resource_open(app, test_user):
    """Create an open (non-restricted) resource."""
    with app.app_context():
        resource = Resource(
            owner_id=test_user.user_id,
            title="Test Room",
            description="A test room",
            category="Study Room",
            location="Test Building",
            capacity=10,
            is_restricted=False,
            status="published",
        )
        db.session.add(resource)
        db.session.commit()
        db.session.refresh(resource)
        return resource


@pytest.fixture
def test_resource_restricted(app, test_user):
    """Create a restricted resource."""
    with app.app_context():
        resource = Resource(
            owner_id=test_user.user_id,
            title="Restricted Room",
            description="A restricted room",
            category="Lab",
            location="Test Building",
            capacity=5,
            is_restricted=True,
            status="published",
        )
        db.session.add(resource)
        db.session.commit()
        db.session.refresh(resource)
        return resource


def test_can_book_no_conflicts(app, test_resource_open, test_user):
    """Test that non-overlapping bookings are allowed."""
    with app.app_context():
        start = datetime.utcnow() + timedelta(hours=1)
        end = start + timedelta(hours=2)
        
        assert can_book(test_resource_open.resource_id, start, end) is True


def test_can_book_with_conflict(app, test_resource_open, test_user):
    """Test that overlapping bookings are rejected."""
    with app.app_context():
        start1 = datetime.utcnow() + timedelta(hours=1)
        end1 = start1 + timedelta(hours=2)
        
        # Create first booking
        booking1 = Booking(
            resource_id=test_resource_open.resource_id,
            user_id=test_user.user_id,
            start_time=start1,
            end_time=end1,
            status="approved",
        )
        db.session.add(booking1)
        db.session.commit()
        
        # Try to book overlapping time
        start2 = start1 + timedelta(minutes=30)  # Overlaps
        end2 = end1 + timedelta(hours=1)
        
        assert can_book(test_resource_open.resource_id, start2, end2) is False


def test_booking_workflow_open_resource(app, test_resource_open, test_user):
    """Test that open resources get auto-approved."""
    with app.app_context():
        start = datetime.utcnow() + timedelta(hours=1)
        end = start + timedelta(hours=2)
        
        bookings, status = create_booking_with_workflow(
            test_resource_open,
            test_user.user_id,
            start,
            end,
        )
        
        assert bookings is not None
        assert len(bookings) == 1
        assert status == "approved"
        assert bookings[0].status == "approved"


def test_booking_workflow_restricted_resource(app, test_resource_restricted, test_user):
    """Test that restricted resources require approval."""
    with app.app_context():
        start = datetime.utcnow() + timedelta(hours=1)
        end = start + timedelta(hours=2)
        
        bookings, status = create_booking_with_workflow(
            test_resource_restricted,
            test_user.user_id,
            start,
            end,
        )
        
        assert bookings is not None
        assert len(bookings) == 1
        assert status == "pending"
        assert bookings[0].status == "pending"


def test_overlapping_bookings_detection(app, test_resource_open, test_user):
    """Test DAL function for detecting overlapping bookings."""
    with app.app_context():
        start1 = datetime.utcnow() + timedelta(hours=1)
        end1 = start1 + timedelta(hours=2)
        
        booking1 = Booking(
            resource_id=test_resource_open.resource_id,
            user_id=test_user.user_id,
            start_time=start1,
            end_time=end1,
            status="approved",
        )
        db.session.add(booking1)
        db.session.commit()
        
        # Check for overlaps
        overlaps = overlapping_bookings_for_resource(
            test_resource_open.resource_id,
            start1 + timedelta(minutes=30),  # Overlaps
            end1 + timedelta(hours=1),
        )
        
        assert len(overlaps) == 1
        assert overlaps[0].booking_id == booking1.booking_id


def test_no_overlap_for_different_times(app, test_resource_open, test_user):
    """Test that non-overlapping times don't conflict."""
    with app.app_context():
        start1 = datetime.utcnow() + timedelta(hours=1)
        end1 = start1 + timedelta(hours=2)
        
        booking1 = Booking(
            resource_id=test_resource_open.resource_id,
            user_id=test_user.user_id,
            start_time=start1,
            end_time=end1,
            status="approved",
        )
        db.session.add(booking1)
        db.session.commit()
        
        # Check for overlaps with non-overlapping time
        overlaps = overlapping_bookings_for_resource(
            test_resource_open.resource_id,
            end1 + timedelta(hours=1),  # After first booking
            end1 + timedelta(hours=3),
        )
        
        assert len(overlaps) == 0


def test_host_rating_aggregation(app, test_resource_open, test_user):
    """Ensure host and resource rating aggregations reflect submitted reviews."""
    with app.app_context():
        reviewer = User(
            name="Reviewer",
            email="reviewer@iu.edu",
            password_hash="secret",
            role="student",
        )
        db.session.add(reviewer)
        db.session.commit()

        start_time = datetime.utcnow() - timedelta(days=2)
        booking = Booking(
            resource_id=test_resource_open.resource_id,
            user_id=reviewer.user_id,
            start_time=start_time,
            end_time=start_time + timedelta(hours=1),
            status="completed",
        )
        db.session.add(booking)
        db.session.commit()

        review = Review(
            booking_id=booking.booking_id,
            resource_id=test_resource_open.resource_id,
            reviewer_id=reviewer.user_id,
            rating=4,
            host_id=test_resource_open.owner_id,
            host_rating=5,
        )
        db.session.add(review)
        db.session.commit()

        host_avg, host_count = get_average_host_rating(test_resource_open.owner_id)
        assert host_count == 1
        assert host_avg == pytest.approx(5.0)

        host_map = build_host_rating_map([test_resource_open.owner_id])
        assert host_map[test_resource_open.owner_id]["count"] == 1

        resource_map = build_resource_rating_map([test_resource_open.resource_id])
        assert resource_map[test_resource_open.resource_id]["avg"] == pytest.approx(4.0)
