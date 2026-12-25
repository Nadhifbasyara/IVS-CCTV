"""analitik pelanggan"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PostgreSQL menolak nilai enum baru dipakai di transaksi yang menambahkannya.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE alertkind ADD VALUE IF NOT EXISTS 'queue_long'")
        op.execute("ALTER TYPE endreason ADD VALUE IF NOT EXISTS 'normal'")
    op.create_index('uq_alerts_open_queue', 'alerts', ['zone_id'], unique=True, postgresql_where=sa.text("ended_at IS NULL AND kind = 'queue_long'"))
    op.add_column('cameras', sa.Column('modules', JSONB(), server_default='["pelanggan", "pegawai"]', nullable=False))
    op.add_column('zones', sa.Column('queue_limit', sa.Integer(), server_default='5', nullable=False))
    op.create_table('door_crossings',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('zone_id', sa.Integer(), nullable=False),
    sa.Column('source', sa.String(), nullable=False),
    sa.Column('track_id', sa.Integer(), nullable=False),
    sa.Column('at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('direction', sa.Enum('in', 'out', name='direction'), nullable=False),
    sa.Column('person', sa.Integer(), nullable=True),
    sa.Column('returning', sa.Boolean(), server_default='false', nullable=False),
    sa.ForeignKeyConstraint(['zone_id'], ['zones.id'], name=op.f('fk_door_crossings_zone_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_door_crossings')),
    sa.UniqueConstraint('zone_id', 'at', 'track_id', name=op.f('uq_door_crossings_zone_id_at_track_id'))
    )
    op.create_table('zone_visits',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('zone_id', sa.Integer(), nullable=False),
    sa.Column('source', sa.String(), nullable=False),
    sa.Column('person', sa.Integer(), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('until_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('observed_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('state', sa.Enum('open', 'done', 'incomplete', name='visitstate'), nullable=False),
    sa.ForeignKeyConstraint(['zone_id'], ['zones.id'], name=op.f('fk_zone_visits_zone_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_zone_visits')),
    sa.UniqueConstraint('zone_id', 'started_at', 'person', name=op.f('uq_zone_visits_zone_id_started_at_person'))
    )
    op.create_table('camera_hours',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('camera_id', sa.Integer(), nullable=False),
    sa.Column('source', sa.String(), nullable=False),
    sa.Column('hour', sa.DateTime(timezone=True), nullable=False),
    sa.Column('run', sa.String(), nullable=False),
    sa.Column('observed_seconds', sa.Float(), nullable=False),
    sa.Column('cells', JSONB(), nullable=False),
    sa.ForeignKeyConstraint(['camera_id'], ['cameras.id'], name=op.f('fk_camera_hours_camera_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_camera_hours')),
    sa.UniqueConstraint('camera_id', 'hour', 'run', name=op.f('uq_camera_hours_camera_id_hour_run'))
    )
    op.create_table('module_states',
    sa.Column('camera_id', sa.Integer(), nullable=False),
    sa.Column('module', sa.String(), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('state', JSONB(), nullable=False),
    sa.ForeignKeyConstraint(['camera_id'], ['cameras.id'], name=op.f('fk_module_states_camera_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('camera_id', 'module', name=op.f('pk_module_states'))
    )


def downgrade() -> None:
    """Nilai enum yang ditambahkan dibiarkan, karena PostgreSQL tidak bisa menghapusnya."""
    for table in ('module_states', 'camera_hours', 'zone_visits', 'door_crossings'):
        op.drop_table(table)
    op.drop_column('zones', 'queue_limit')
    op.drop_column('cameras', 'modules')
    op.drop_index('uq_alerts_open_queue', 'alerts')
    op.execute("DELETE FROM alerts WHERE kind = 'queue_long' OR end_reason = 'normal'")
    for name in ('visitstate', 'direction'):
        sa.Enum(name=name).drop(op.get_bind())
