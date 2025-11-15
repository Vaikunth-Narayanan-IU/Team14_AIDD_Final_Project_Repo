"""
Script to assign owners to all resources that don't have owners.
Assigns resources to admin/staff/faculty users in the database.
"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src import create_app
from src.extensions import db
from src.models.resource import Resource
from src.models.user import User


def assign_resource_owners():
    """Assign owners to all resources without owners."""
    app = create_app()
    
    with app.app_context():
        # Get all resources without owners
        resources_no_owner = Resource.query.filter_by(owner_id=None).all()
        
        if not resources_no_owner:
            print("✅ All resources already have owners!")
            return
        
        # Get potential owners (admin, staff, faculty - in that priority order)
        admin_users = User.query.filter_by(role='admin').all()
        staff_users = User.query.filter_by(role='staff').all()
        faculty_users = User.query.filter_by(role='faculty').all()
        
        # Combine in priority order: admin first, then staff, then faculty
        potential_owners = admin_users + staff_users + faculty_users
        
        if not potential_owners:
            print("❌ No admin, staff, or faculty users found!")
            print("   Please create at least one admin/staff/faculty user first.")
            return
        
        # Distribute resources evenly among available owners
        owner_index = 0
        assigned = 0
        
        for resource in resources_no_owner:
            # Cycle through available owners
            owner = potential_owners[owner_index % len(potential_owners)]
            resource.owner_id = owner.user_id
            assigned += 1
            owner_index += 1
            print(f"✅ Assigned '{resource.title}' to {owner.name} ({owner.role})")
        
        db.session.commit()
        print(f"\n✅ Successfully assigned owners to {assigned} resource(s)!")


if __name__ == "__main__":
    assign_resource_owners()

