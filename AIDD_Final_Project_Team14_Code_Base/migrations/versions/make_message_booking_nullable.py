"""make_message_booking_nullable

Revision ID: make_message_nullable
Revises: 2232de67085c
Create Date: 2025-01-15 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'make_message_nullable'
down_revision = '4f1a3894c5e1'
branch_labels = None
depends_on = None


def upgrade():
    # Make booking_id nullable
    op.alter_column('messages', 'booking_id',
                   existing_type=sa.Integer(),
                   nullable=True)
    
    # Add resource_id column
    op.add_column('messages', sa.Column('resource_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_messages_resource', 'messages', 'resources', ['resource_id'], ['resource_id'])
    
    # Add read_at column
    op.add_column('messages', sa.Column('read_at', sa.DateTime(), nullable=True))


def downgrade():
    # Remove read_at
    op.drop_column('messages', 'read_at')
    
    # Remove resource_id
    op.drop_constraint('fk_messages_resource', 'messages', type_='foreignkey')
    op.drop_column('messages', 'resource_id')
    
    # Make booking_id required again (set NULL values to a default booking if needed)
    op.alter_column('messages', 'booking_id',
                   existing_type=sa.Integer(),
                   nullable=False)

