import json
from datetime import datetime
from ..extensions import db


def _serialize_list(values):
    items = [v.strip() for v in (values or []) if v and v.strip()]
    return json.dumps(items) if items else None


def _deserialize_list(value):
    if not value:
        return []
    try:
        data = json.loads(value)
        if isinstance(data, list):
            return [str(item) for item in data]
        if isinstance(data, str):
            return [data]
    except (json.JSONDecodeError, TypeError):
        # fallback for legacy comma-separated storage
        return [part.strip() for part in value.split(",") if part.strip()]
    return []

class Resource(db.Model):
    __tablename__ = "resources"

    resource_id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.user_id"))
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(80))
    location = db.Column(db.String(160))
    capacity = db.Column(db.Integer)
    images = db.Column(db.Text)  # JSON string of URLs/paths
    availability_rules = db.Column(db.Text)  # JSON string (recurrence etc.)
    equipment = db.Column(db.Text)  # JSON / comma-separated equipment list
    is_restricted = db.Column(db.Boolean, default=False)  # if True, requires staff/admin approval
    status = db.Column(db.String(20), default="draft")  # draft/published/archived
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    bookings = db.relationship("Booking", backref="resource", lazy=True)
    reviews = db.relationship("Review", backref="resource", lazy=True)

    @property
    def image_list(self):
        return _deserialize_list(self.images)

    @property
    def equipment_list(self):
        return _deserialize_list(self.equipment)

    @property
    def availability_list(self):
        return _deserialize_list(self.availability_rules)

    def set_images(self, items):
        self.images = _serialize_list(items)

    def set_equipment(self, items):
        self.equipment = _serialize_list(items)

    def set_availability_rules(self, items):
        self.availability_rules = _serialize_list(items)


# Convenience exports for controllers/forms
serialize_resource_list = _serialize_list
deserialize_resource_list = _deserialize_list
