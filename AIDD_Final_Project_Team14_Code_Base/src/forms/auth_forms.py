from email_validator import EmailNotValidError, validate_email
from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, EqualTo, ValidationError

from ..models.user import User

ROLE_CHOICES = [
    ("student", "Student"),
    ("staff", "Staff"),
    ("admin", "Admin"),
]

# Simple keyword-based validation to keep the example configurable.
ROLE_EMAIL_KEYWORDS = {
    "student": ["student", ".edu"],
    "staff": ["staff", "faculty"],
    "admin": ["admin", "it"],
}

ROLE_EMAIL_MESSAGES = {
    "student": "Student accounts must use an academic address (include 'student' or end with .edu).",
    "staff": "Staff accounts should use an address that includes 'staff' or 'faculty'.",
    "admin": "Admin accounts must reference 'admin' or 'it' in the email.",
}


class RegistrationForm(FlaskForm):
    name = StringField("Full name", validators=[DataRequired(), Length(min=2, max=120)])
    role = SelectField("Role", choices=ROLE_CHOICES, validators=[DataRequired()])
    email = StringField("Email", validators=[DataRequired(), Length(max=255)])
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=8, message="Use at least 8 characters.")],
    )
    confirm_password = PasswordField(
        "Confirm password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Create account")

    def validate_email(self, field):
        if not field.data:
            raise ValidationError("Email is required.")
        
        # Get role for better error messages
        role = self.role.data if hasattr(self, 'role') and self.role.data else None
        examples = {
            "student": "student@iu.edu",
            "staff": "staff@indiana.edu",
            "admin": "admin@iu.edu"
        }
        example = examples.get(role, "user@iu.edu")
        
        # Strip and normalize
        email = field.data.strip().lower()
        
        # Basic format check - must have @ and domain with TLD
        if "@" not in email:
            raise ValidationError(
                f"Invalid email format. Email must contain '@' symbol. Example: {example}"
            )
        
        parts = email.split("@")
        if len(parts) != 2:
            raise ValidationError(
                f"Invalid email format. Email must have exactly one '@' symbol. Example: {example}"
            )
        
        local_part, domain = parts
        if not local_part:
            raise ValidationError(
                f"Invalid email format. Email must have text before '@'. Example: {example}"
            )
        
        if not domain:
            raise ValidationError(
                f"Invalid email format. Email must have a domain after '@'. Example: {example}"
            )
        
        # Domain must have at least one dot (for TLD)
        if "." not in domain:
            raise ValidationError(
                f"Invalid email format. Domain must include a top-level domain (e.g., .edu, .com). Example: {example}"
            )
        
        # Domain cannot end with a dot
        if domain.endswith("."):
            raise ValidationError(
                f"Invalid email format. Domain cannot end with a period. Example: {example}"
            )
        
        # Use email_validator for strict validation
        try:
            normalized = validate_email(email, check_deliverability=False).email
        except EmailNotValidError as exc:
            # Provide user-friendly error with example
            error_msg = f"Invalid email format. {str(exc)}"
            error_msg += f" Example format: {example}"
            raise ValidationError(error_msg)

        email = normalized.lower()
        field.data = email
        
        # Check if email already exists
        if User.query.filter_by(email=email).first():
            raise ValidationError(
                "An account with that email already exists. Please use a different email or try logging in."
            )

        # Role-based email validation
        role = self.role.data
        keywords = [k.lower() for k in ROLE_EMAIL_KEYWORDS.get(role, [])]
        if keywords and not any(k in email for k in keywords):
            message = ROLE_EMAIL_MESSAGES.get(role, "Email does not meet the role requirement.")
            examples = {
                "student": "student@iu.edu or user@student.university.edu",
                "staff": "staff@indiana.edu or faculty@iu.edu",
                "admin": "admin@iu.edu or it@indiana.edu"
            }
            example = examples.get(role, "user@iu.edu")
            raise ValidationError(f"{message} Example formats: {example}")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Length(max=255)])
    password = PasswordField("Password", validators=[DataRequired()])
    remember_me = BooleanField("Remember me")
    submit = SubmitField("Sign in")

    def validate_email(self, field):
        if not field.data:
            raise ValidationError("Email is required.")
        
        email = field.data.strip().lower()
        if "@" not in email or "." not in email.split("@")[1]:
            raise ValidationError(
                "Invalid email format. Please use a valid email address like: user@iu.edu"
            )
        
        try:
            field.data = validate_email(email, check_deliverability=False).email.lower()
        except EmailNotValidError as exc:
            error_msg = str(exc)
            error_msg += " Example format: user@iu.edu"
            raise ValidationError(error_msg)
