from flask_wtf import FlaskForm
from wtforms import RadioField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length


class ReviewForm(FlaskForm):
    rating = RadioField(
        "Rating",
        choices=[
            ("5", "Excellent"),
            ("4", "Good"),
            ("3", "Average"),
            ("2", "Poor"),
            ("1", "Terrible"),
        ],
        coerce=int,
        validators=[DataRequired()],
        default=5,
    )
    comment = TextAreaField(
        "Feedback",
        validators=[Length(max=2000)],
        render_kw={"rows": 4, "placeholder": "What worked well? What can improve?"},
    )
    host_rating = RadioField(
        "Host rating",
        choices=[
            ("5", "Excellent"),
            ("4", "Great"),
            ("3", "Okay"),
            ("2", "Needs improvement"),
            ("1", "Unacceptable"),
        ],
        coerce=int,
        validators=[DataRequired()],
        default=5,
    )
    host_comment = TextAreaField(
        "Host feedback",
        validators=[Length(max=2000)],
        render_kw={"rows": 3, "placeholder": "Tell us about the host support and responsiveness."},
    )
    submit = SubmitField("Submit review")
