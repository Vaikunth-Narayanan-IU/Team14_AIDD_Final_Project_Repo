from functools import wraps
from flask_login import current_user
from flask import abort

def role_required(*roles):
    """Restrict a view to users with one of the given roles."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                abort(401)
            if current_user.role not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def staff_or_above_required(fn):
    """Restrict a view to staff, faculty, or admin users (not students)."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            abort(401)
        if current_user.role not in ("staff", "faculty", "admin"):
            abort(403)
        return fn(*args, **kwargs)
    return wrapper


def can_create_resource(user):
    """Check if user can create resources (staff, faculty, admin only)."""
    return user.is_authenticated and user.role in ("staff", "faculty", "admin")


def can_manage_resource(user, resource):
    """Check if user can manage (edit/delete) a resource."""
    if not user.is_authenticated:
        return False
    # Admin can manage any resource
    if user.role == "admin":
        return True
    # Staff/faculty can manage their own resources
    if user.role in ("staff", "faculty") and resource.owner_id == user.user_id:
        return True
    return False


def can_approve_bookings(user, resource=None):
    """Check if user can approve bookings."""
    if not user.is_authenticated:
        return False
    # Admin can approve any booking
    if user.role == "admin":
        return True
    # Staff/faculty can approve bookings for their own resources
    if user.role in ("staff", "faculty"):
        if resource is None:
            return True  # Can approve bookings for their resources
        return resource.owner_id == user.user_id
    return False
