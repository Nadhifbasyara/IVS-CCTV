"""waktu pengamatan kamera dan jumlah orang di alert antrean"""

from alembic import op
import sqlalchemy as sa

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('camera_hours', sa.Column('observed_at', sa.DateTime(timezone=True), nullable=True))
    # Baris lama hanya perlu waktu yang sudah lewat.
    op.execute("UPDATE camera_hours SET observed_at = hour")
    op.alter_column('camera_hours', 'observed_at', nullable=False)
    op.add_column('alerts', sa.Column('people', sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column('alerts', 'people')
    op.drop_column('camera_hours', 'observed_at')
