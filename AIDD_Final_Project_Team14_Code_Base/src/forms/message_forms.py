from flask_wtf import FlaskForm
from wtforms import SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length


class MessageForm(FlaskForm):
    body = TextAreaField(
        "Message",
        validators=[DataRequired(), Length(min=1, max=2000)],
        render_kw={"rows": 3, "placeholder": "Type your message..."},
    )
    submit = SubmitField("Send")
