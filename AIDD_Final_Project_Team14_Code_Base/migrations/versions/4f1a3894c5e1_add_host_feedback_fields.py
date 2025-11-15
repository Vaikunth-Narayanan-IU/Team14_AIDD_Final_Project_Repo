"""add host feedback fields to reviews

Revision ID: 4f1a3894c5e1
Revises: 2232de67085c
Create Date: 2025-01-10 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '4f1a3894c5e1'
down_revision = '2232de67085c'
branch_labels = None
depends_on = None


def upgrade():
    # Use batch mode for SQLite compatibility - add columns first
    with op.batch_alter_table('reviews', schema=None) as batch_op:
        batch_op.add_column(sa.Column('host_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('host_rating', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('host_comment', sa.Text(), nullable=True))
    
    # Add foreign key constraint separately (SQLite limitation)
    # Note: SQLite doesn't support adding FK constraints via ALTER TABLE,
    # so we'll skip the FK constraint creation for SQLite
    bind = op.get_bind()
    if bind.dialect.name != 'sqlite':
        op.create_foreign_key('fk_reviews_host_id_users', 'reviews', 'users', ['host_id'], ['user_id'])

    # Backfill host_id from resource owner
    metadata = sa.MetaData()
    metadata.reflect(bind=bind, only=('reviews', 'resources'))
    reviews = metadata.tables['reviews']
    resources = metadata.tables['resources']

    join_stmt = sa.select(reviews.c.review_id, resources.c.owner_id).select_from(
        reviews.join(resources, reviews.c.resource_id == resources.c.resource_id)
    )

    results = bind.execute(join_stmt).all()
    for review_id, owner_id in results:
        if owner_id is not None:
            bind.execute(
                reviews.update()
                .where(reviews.c.review_id == review_id)
                .values(host_id=owner_id)
            )


def downgrade():
    # Use batch mode for SQLite compatibility
    with op.batch_alter_table('reviews', schema=None) as batch_op:
        batch_op.drop_constraint('fk_reviews_host_id_users', type_='foreignkey')
        batch_op.drop_column('host_comment')
        batch_op.drop_column('host_rating')
        batch_op.drop_column('host_id')
