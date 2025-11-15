"""
IU Resource Seeding Script

Idempotent seeding of default Indiana University resources.
Can be safely re-run without creating duplicates.
"""
import sys
from pathlib import Path

# Add parent directory to path to import app modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from src import create_app
from src.extensions import db
from src.data_access.resources_dal import get_resource, create_resource
from src.models.resource import Resource


# Default IU resources to seed
IU_RESOURCES = [
    {
        "title": "Wells Library – Group Study Room 401",
        "description": "A quiet group study room on the 4th floor of Wells Library, perfect for collaborative work. Features whiteboard and large table.",
        "category": "Study Room",
        "location": "IU Bloomington – Wells Library",
        "capacity": 6,
        "is_restricted": False,
        "status": "published",
        "equipment": ["Whiteboard", "Projector", "Large table"],
        "availability_rules": ["Monday-Friday: 8am-10pm", "Weekend: 10am-8pm"],
        "images": ["https://images.unsplash.com/photo-1521587760476-6c12a4b040da?auto=format&fit=crop&w=1200&q=80"],
    },
    {
        "title": "Luddy Hall – Collaboration Space 2.110",
        "description": "Modern collaboration space in Luddy Hall with AV equipment and flexible seating. Ideal for team projects and presentations.",
        "category": "Collaboration Space",
        "location": "IU Bloomington – Luddy Hall",
        "capacity": 8,
        "is_restricted": True,
        "status": "published",
        "equipment": ["Smart board", "Video conferencing", "Flexible seating"],
        "availability_rules": ["Monday-Friday: 7am-11pm", "Requires staff approval"],
        "images": ["https://images.unsplash.com/photo-1522071820081-009f0129c71c?auto=format&fit=crop&w=1200&q=80"],
    },
    {
        "title": "Kelley Graduate Lounge – Project Room A",
        "description": "Private project room in the Kelley School of Business graduate lounge. Quiet space for focused work or small group meetings.",
        "category": "Study Room",
        "location": "IU Bloomington – Hodge Hall (Kelley)",
        "capacity": 4,
        "is_restricted": False,
        "status": "published",
        "equipment": ["Whiteboard", "Monitor"],
        "availability_rules": ["Monday-Friday: 8am-9pm"],
        "images": ["https://images.unsplash.com/photo-1521587760476-6c12a4b040da?auto=format&fit=crop&w=1200&q=80"],
    },
    {
        "title": "IU Auditorium – Rehearsal Room",
        "description": "Spacious rehearsal room in the IU Auditorium building. Suitable for performing arts groups, music rehearsals, and large presentations.",
        "category": "Event Space",
        "location": "IU Bloomington – IU Auditorium",
        "capacity": 20,
        "is_restricted": True,
        "status": "published",
        "equipment": ["Piano", "Sound system", "Mirrors", "Stage lighting"],
        "availability_rules": ["Monday-Sunday: 9am-10pm", "Requires staff approval"],
        "images": ["https://images.unsplash.com/photo-1492684223066-81342ee5ff30?auto=format&fit=crop&w=1200&q=80"],
    },
    {
        "title": "SPEA Lab – Computer Lab 101",
        "description": "Computer lab in the O'Neill School of Public and Environmental Affairs. Equipped with specialized software for policy analysis and research.",
        "category": "Computer Lab",
        "location": "IU Bloomington – O'Neill/SPEA",
        "capacity": 30,
        "is_restricted": True,
        "status": "published",
        "equipment": ["30 workstations", "SPSS/Stata software", "Printers", "Projector"],
        "availability_rules": ["Monday-Friday: 8am-8pm", "Reserved for classes & workshops"],
        "images": ["https://images.unsplash.com/photo-1516321318423-f06f85e504b3?auto=format&fit=crop&w=1200&q=80"],
    },
]


def seed_resources(owner_map: dict = None):
    """
    Seed IU resources if they don't already exist.
    
    Args:
        owner_map: Dict mapping resource index to owner_id. If None, resources will have no owner.
    
    Returns:
        tuple: (created_count, skipped_count)
    """
    created = 0
    skipped = 0
    
    for idx, resource_data in enumerate(IU_RESOURCES):
        # Check if resource already exists by title + location (unique combination)
        existing = Resource.query.filter_by(
            title=resource_data["title"],
            location=resource_data["location"]
        ).first()
        
        if existing:
            print(f"⏭️  Skipping: {resource_data['title']} (already exists)")
            skipped += 1
            continue
        
        # Prepare equipment and availability_rules as JSON strings
        from src.models.resource import serialize_resource_list
        
        # Get owner_id for this resource (if provided in map)
        owner_id = owner_map.get(idx) if owner_map else None
        
        resource = create_resource(
            owner_id=owner_id,
            title=resource_data["title"],
            description=resource_data["description"],
            category=resource_data["category"],
            location=resource_data["location"],
            capacity=resource_data["capacity"],
            is_restricted=resource_data["is_restricted"],
            status=resource_data["status"],
            equipment=serialize_resource_list(resource_data.get("equipment", [])),
            availability_rules=serialize_resource_list(resource_data.get("availability_rules", [])),
            images=serialize_resource_list(resource_data.get("images", [])),
        )
        
        print(f"✅ Created: {resource.title}")
        created += 1
    
    return created, skipped


def main():
    """CLI entry point for seeding."""
    app = create_app()
    
    with app.app_context():
        from src.models.user import User
        
        # Find one user of each role to assign as owners
        admin = User.query.filter_by(role="admin").first()
        staff = User.query.filter_by(role="staff").first()
        student = User.query.filter_by(role="student").first()
        
        # Create owner map: split resources between roles
        # Restricted resources go to admin/staff only (no students)
        # Non-restricted can go to any role
        owner_map = {}
        
        # Resource 0: Wells Library (non-restricted) -> Student
        if student:
            owner_map[0] = student.user_id
        
        # Resource 1: Luddy Hall (restricted) -> Admin
        if admin:
            owner_map[1] = admin.user_id
        
        # Resource 2: Kelley (non-restricted) -> Staff
        if staff:
            owner_map[2] = staff.user_id
        
        # Resource 3: IU Auditorium (restricted) -> Staff
        if staff:
            owner_map[3] = staff.user_id
        
        # Resource 4: SPEA Lab (restricted) -> Admin
        if admin:
            owner_map[4] = admin.user_id
        
        # Fallback: if no users found, use None
        if not any(owner_map.values()):
            print("⚠️  No users found. Resources will be created without owners.")
            print("   Please create users first, then re-run this script.")
        else:
            print("🌱 Seeding IU resources with role-based ownership...\n")
            print("   - Restricted resources assigned to Admin/Staff only")
            print("   - Non-restricted resources assigned across all roles\n")
        
        created, skipped = seed_resources(owner_map=owner_map)
        
        print(f"\n📊 Summary: {created} created, {skipped} skipped")


if __name__ == "__main__":
    main()

