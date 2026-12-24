"""area kerja, alert, dan telegram"""

from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('zones', sa.Column('alert_after_minutes', sa.Integer(), server_default='5', nullable=False))
    op.add_column('zones', sa.Column('empty_after_seconds', sa.Integer(), server_default='10', nullable=False))
    op.add_column('zones', sa.Column('starts_at', sa.Time(), nullable=True))
    op.add_column('zones', sa.Column('ends_at', sa.Time(), nullable=True))
    op.add_column('users', sa.Column('telegram_chat_id', sa.BigInteger(), nullable=True))
    op.add_column('users', sa.Column('telegram_enabled', sa.Boolean(), server_default='false', nullable=False))
    op.execute("UPDATE users SET telegram_enabled = true WHERE role = 'admin'")
    op.create_table('work_area_periods',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('zone_id', sa.Integer(), nullable=False),
    sa.Column('status', sa.Enum('occupied', 'empty', name='areastatus'), nullable=False),
    sa.Column('source', sa.String(), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('until_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('observed_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['zone_id'], ['zones.id'], name=op.f('fk_work_area_periods_zone_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_work_area_periods')),
    sa.UniqueConstraint('zone_id', 'started_at', name=op.f('uq_work_area_periods_zone_id_started_at'))
    )
    op.create_table('alerts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('store_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.Enum('area_empty', 'camera_offline', name='alertkind'), nullable=False),
    sa.Column('camera_id', sa.Integer(), nullable=True),
    sa.Column('zone_id', sa.Integer(), nullable=True),
    sa.Column('period_id', sa.Integer(), nullable=True),
    sa.Column('subject', sa.String(), nullable=False),
    sa.Column('source', sa.String(), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('opened_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('end_reason', sa.Enum('filled', 'unknown', 'off_duty', 'online', 'removed', name='endreason'), nullable=True),
    sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['camera_id'], ['cameras.id'], name=op.f('fk_alerts_camera_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['period_id'], ['work_area_periods.id'], name=op.f('fk_alerts_period_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['store_id'], ['stores.id'], name=op.f('fk_alerts_store_id')),
    sa.ForeignKeyConstraint(['zone_id'], ['zones.id'], name=op.f('fk_alerts_zone_id'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_alerts'))
    )
    op.create_index('ix_alerts_store', 'alerts', ['store_id', 'id'], unique=False)
    op.create_index('uq_alerts_open_zone', 'alerts', ['zone_id'], unique=True, postgresql_where=sa.text("ended_at IS NULL AND kind = 'area_empty'"))
    op.create_index('uq_alerts_open_camera', 'alerts', ['camera_id'], unique=True, postgresql_where=sa.text("ended_at IS NULL AND kind = 'camera_offline'"))
    op.create_table('alert_messages',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('alert_id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('event', sa.Enum('opened', 'ended', name='messageevent'), nullable=False),
    sa.Column('status', sa.Enum('pending', 'sent', 'failed', name='messagestatus'), server_default='pending', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('next_try_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('attempts', sa.Integer(), server_default='0', nullable=False),
    sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['alert_id'], ['alerts.id'], name=op.f('fk_alert_messages_alert_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_alert_messages_user_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_alert_messages')),
    sa.UniqueConstraint('alert_id', 'user_id', 'event', name=op.f('uq_alert_messages_alert_id_user_id_event'))
    )
    op.create_table('telegram_links',
    sa.Column('code_hash', sa.String(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_telegram_links_user_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('code_hash', name=op.f('pk_telegram_links')),
    sa.UniqueConstraint('user_id', name=op.f('uq_telegram_links_user_id'))
    )


def downgrade() -> None:
    for table in ('telegram_links', 'alert_messages', 'alerts', 'work_area_periods'):
        op.drop_table(table)
    for column in ('telegram_enabled', 'telegram_chat_id'):
        op.drop_column('users', column)
    for column in ('ends_at', 'starts_at', 'empty_after_seconds', 'alert_after_minutes'):
        op.drop_column('zones', column)
    for name in ('messagestatus', 'messageevent', 'endreason', 'alertkind', 'areastatus'):
        sa.Enum(name=name).drop(op.get_bind())
