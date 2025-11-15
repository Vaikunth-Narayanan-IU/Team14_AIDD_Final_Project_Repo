from flask import Flask, render_template
from dotenv import load_dotenv
from .extensions import db, migrate, login_manager, bcrypt, csrf, mail
from .controllers.auth_routes import auth_bp
from .controllers.resource_routes import resources_bp
from .controllers.booking_routes import bookings_bp
from .controllers.admin_routes import admin_bp
from .controllers.message_routes import message_bp
from .controllers.review_routes import reviews_bp
from .controllers.assistant_routes import assistant_bp
from .models.user import User

def create_app(config_object="config.DevConfig"):
    # Load environment variables from .env file
    load_dotenv()
    
    app = Flask(__name__, template_folder="views", static_folder="static")
    app.config.from_object(config_object)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    bcrypt.init_app(app)
    csrf.init_app(app)
    mail.init_app(app)

    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(resources_bp, url_prefix="/resources")
    app.register_blueprint(bookings_bp, url_prefix="/bookings")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(message_bp, url_prefix="/messages")
    app.register_blueprint(reviews_bp, url_prefix="/reviews")
    app.register_blueprint(assistant_bp, url_prefix="/assistant")

    login_manager.login_view = "auth.login"

    @login_manager.user_loader
    def load_user(user_id: str):
        return User.query.get(int(user_id)) if user_id else None

    @app.route("/")
    def home():
        from .models.resource import Resource
        from .models.booking import Booking
        from .models.user import User
        from .services.rating_service import build_resource_rating_map
        from sqlalchemy import func
        
        # Get stats for homepage
        stats = {
            "resources": Resource.query.filter_by(status="published").count(),
            "bookings": Booking.query.filter(Booking.status.in_(["approved", "pending"])).count(),
            "users": User.query.count(),
            "categories": db.session.query(func.count(func.distinct(Resource.category))).filter_by(status="published").scalar() or 0,
        }
        
        # Get top-rated resources (at least 3 reviews with avg >= 4.0)
        all_published = Resource.query.filter_by(status="published").all()
        resource_ids = [r.resource_id for r in all_published]
        rating_map = build_resource_rating_map(resource_ids)
        
        # Filter for top-rated: at least 3 reviews and avg >= 4.0
        top_rated_resources = []
        for resource in all_published:
            rating_info = rating_map.get(resource.resource_id, {"avg": 0, "count": 0})
            if rating_info["count"] >= 3 and rating_info["avg"] >= 4.0:
                top_rated_resources.append({
                    "resource": resource,
                    "rating": rating_info["avg"],
                    "review_count": rating_info["count"]
                })
        
        # Sort by rating (descending) and limit to top 6
        top_rated_resources.sort(key=lambda x: x["rating"], reverse=True)
        top_rated_resources = top_rated_resources[:6]
        
        # Get sample reviews for display
        from .models.review import Review
        sample_reviews = []
        for item in top_rated_resources[:3]:
            resource = item["resource"]
            reviews = Review.query.filter_by(resource_id=resource.resource_id).order_by(Review.created_at.desc()).limit(1).all()
            if reviews:
                sample_reviews.append({
                    "resource": resource,
                    "review": reviews[0]
                })
        
        return render_template("home.html", stats=stats, top_rated_resources=top_rated_resources, sample_reviews=sample_reviews)
    
    # Register CLI command for seeding resources
    @app.cli.command("seed-resources")
    def seed_resources_command():
        """Seed default IU resources."""
        from scripts.seed_resources import main
        main()
    
    # Register CLI command for seeding reviews
    @app.cli.command("seed-reviews")
    def seed_reviews_command():
        """Seed boilerplate reviews for resources."""
        from scripts.seed_reviews import main
        main()
    
    # Register CLI command for assigning resource owners
    @app.cli.command("assign-owners")
    def assign_owners_command():
        """Assign owners to all resources that don't have owners."""
        from scripts.assign_resource_owners import assign_resource_owners
        assign_resource_owners()

    return app
