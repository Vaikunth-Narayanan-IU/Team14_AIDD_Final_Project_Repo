from datetime import timedelta

from flask_wtf import FlaskForm
from wtforms import IntegerField, SelectField, SubmitField
from wtforms.fields import DateTimeLocalField
from wtforms.validators import DataRequired, NumberRange, ValidationError


RECURRENCE_CHOICES = [
    ("none", "One time"),
    ("daily", "Daily"),
    ("weekly", "Weekly"),
]


class BookingRequestForm(FlaskForm):
    start_time = DateTimeLocalField(
        "Start time",
        format="%Y-%m-%dT%H:%M",
        validators=[DataRequired()],
    )
    end_time = DateTimeLocalField(
        "End time",
        format="%Y-%m-%dT%H:%M",
        validators=[DataRequired()],
    )
    recurrence_frequency = SelectField("Recurrence", choices=RECURRENCE_CHOICES, default="none")
    recurrence_count = IntegerField(
        "Occurrences",
        default=1,
        validators=[NumberRange(min=1, max=10, message="Choose between 1 and 10 occurrences.")],
    )
    submit = SubmitField("Request booking")

    def validate_end_time(self, field):
        if self.start_time.data and field.data and field.data <= self.start_time.data:
            raise ValidationError("End must be after start.")

    def validate_recurrence_count(self, field):
        if (self.recurrence_frequency.data == "none" and field.data != 1) or field.data is None:
            field.data = 1

    def recurrence_plan(self):
        freq = self.recurrence_frequency.data
        count = self.recurrence_count.data or 1
        if freq == "none" or count == 1:
            return None
        delta = timedelta(days=1 if freq == "daily" else 7)
        return {"frequency": freq, "count": count, "delta": delta}
