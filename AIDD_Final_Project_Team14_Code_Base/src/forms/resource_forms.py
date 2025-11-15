import re

from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import BooleanField, IntegerField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

STATUS_CHOICES = [
    ("draft", "Draft"),
    ("published", "Published"),
    ("archived", "Archived"),
]


def _split_multi_value(value: str | None):
    if not value:
        return []
    tokens = re.split(r"[\n,;]", value)
    return [token.strip() for token in tokens if token.strip()]


class ResourceForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=160)])
    description = TextAreaField("Description", validators=[Optional(), Length(max=5000)])
    category = StringField("Category", validators=[Optional(), Length(max=80)])
    location = StringField("Location", validators=[Optional(), Length(max=160)])
    capacity = IntegerField("Capacity", validators=[Optional(), NumberRange(min=1, message="Capacity must be at least 1")])
    image_files = FileField(
        "Upload Images",
        description="Upload image files (JPG, PNG, GIF, WebP - max 5MB each). You can select multiple files.",
        validators=[Optional(), FileAllowed(['jpg', 'jpeg', 'png', 'gif', 'webp'], 'Only image files are allowed!')],
        render_kw={"multiple": True},
    )
    image_urls = TextAreaField(
        "Or Paste Image URLs",
        description="One URL per line (or comma separated). You can use this instead of or in addition to uploaded images.",
        validators=[Optional()],
    )
    equipment = TextAreaField(
        "Equipment list",
        description="Comma or line separated equipment names",
        validators=[Optional()],
    )
    availability_rules = TextAreaField(
        "Availability notes",
        description="Describe recurring availability (one rule per line)",
        validators=[Optional()],
    )
    status = SelectField("Status", choices=STATUS_CHOICES, validators=[DataRequired()], default="draft")
    is_restricted = BooleanField("Requires approval workflow")
    submit = SubmitField("Save resource")

    def image_list(self):
        return _split_multi_value(self.image_urls.data)

    def equipment_list(self):
        return _split_multi_value(self.equipment.data)

    def availability_list(self):
        value = self.availability_rules.data or ""
        return [line.strip() for line in value.splitlines() if line.strip()]

    def from_resource(self, resource):
        """Prefill form fields from an existing resource."""
        self.title.data = resource.title
        self.description.data = resource.description
        self.category.data = resource.category
        self.location.data = resource.location
        self.capacity.data = resource.capacity
        self.image_urls.data = "\n".join(resource.image_list)
        self.equipment.data = "\n".join(resource.equipment_list)
        self.availability_rules.data = "\n".join(resource.availability_list)
        self.status.data = resource.status or "draft"
        self.is_restricted.data = resource.is_restricted
