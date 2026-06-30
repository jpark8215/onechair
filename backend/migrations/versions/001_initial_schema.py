"""initial schema

Revision ID: 001_initial_schema
Revises: 
Create Date: 2026-06-28

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = '001_initial_schema'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create stylists table
    op.create_table(
        'stylists',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('email', sa.String(), nullable=False, unique=True),
        sa.Column('phone', sa.String(), nullable=False),
        sa.Column('timezone', sa.String(), nullable=False, server_default='America/Chicago'),
        sa.Column('location_city', sa.String(), nullable=False),
        sa.Column('location_lat', sa.Float(), nullable=True),
        sa.Column('location_lng', sa.Float(), nullable=True),
        sa.Column('services', postgresql.JSON(), nullable=False, server_default='[]'),
        sa.Column('policies', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('working_hours', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('stripe_account_id', sa.String(), nullable=True),
        sa.Column('stripe_onboarded', sa.Boolean(), nullable=False, server_default=False),
        sa.Column('stripe_onboarding_complete', sa.Boolean(), nullable=False, server_default=False),
        sa.Column('google_calendar_id', sa.String(), nullable=True),
        sa.Column('google_refresh_token', sa.Text(), nullable=True),
        sa.Column('google_maps_access_token', sa.Text(), nullable=True),
        sa.Column('google_maps_refresh_token', sa.Text(), nullable=True),
        sa.Column('google_maps_token_expiry', sa.DateTime(timezone=True), nullable=True),
        sa.Column('twilio_account_sid', sa.Text(), nullable=True),
        sa.Column('twilio_auth_token', sa.Text(), nullable=True),
        sa.Column('twilio_messaging_service_sid', sa.String(), nullable=True),
        sa.Column('front_office_number', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
    )
    op.create_index(op.f('ix_stylists_email'), 'stylists', ['email'], unique=True)
    
    # Create conversations table
    op.create_table(
        'conversations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('stylist_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('channel', sa.String(), nullable=False, server_default='sms'),
        sa.Column('customer_phone', sa.String(), nullable=False),
        sa.Column('state', sa.String(), nullable=False, server_default='INIT'),
        sa.Column('collected', postgresql.JSON(), nullable=False, server_default='{}'),
        sa.Column('history', postgresql.JSON(), nullable=False, server_default='[]'),
        sa.Column('last_message_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
    )
    op.create_index(op.f('ix_conversations_stylist_id'), 'conversations', ['stylist_id'])
    op.create_index(op.f('ix_conversations_customer_phone'), 'conversations', ['customer_phone'])
    
    # Create appointments table
    op.create_table(
        'appointments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('stylist_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('conversation_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('client_name', sa.String(), nullable=False),
        sa.Column('client_phone', sa.String(), nullable=False),
        sa.Column('client_location', sa.String(), nullable=True),
        sa.Column('client_distance_miles', postgresql.JSON(), nullable=True),
        sa.Column('service_id', sa.String(), nullable=False),
        sa.Column('service_description', sa.Text(), nullable=True),
        sa.Column('start_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('end_time', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.String(), nullable=False, server_default='tentative'),
        sa.Column('deposit_amount', sa.Numeric(10, 2), nullable=True),
        sa.Column('deposit_status', sa.String(), nullable=True),
        sa.Column('deposit_method', sa.String(), nullable=True),
        sa.Column('stripe_payment_intent', sa.String(), nullable=True),
        sa.Column('stripe_checkout_session', sa.String(), nullable=True),
        sa.Column('google_event_id', sa.String(), nullable=True),
        sa.Column('reminder_sent_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
    )
    op.create_index(op.f('ix_appointments_stylist_id'), 'appointments', ['stylist_id'])
    op.create_index(op.f('ix_appointments_conversation_id'), 'appointments', ['conversation_id'])
    
    # Create webhook_logs table
    op.create_table(
        'webhook_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('webhook_type', sa.String(), nullable=False),
        sa.Column('webhook_id', sa.String(), nullable=False, unique=True),
        sa.Column('processed', sa.String(), nullable=False, server_default='pending'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('now()')),
    )
    op.create_index(op.f('ix_webhook_logs_webhook_id'), 'webhook_logs', ['webhook_id'], unique=True)


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_index(op.f('ix_webhook_logs_webhook_id'), table_name='webhook_logs')
    op.drop_table('webhook_logs')
    
    op.drop_index(op.f('ix_appointments_conversation_id'), table_name='appointments')
    op.drop_index(op.f('ix_appointments_stylist_id'), table_name='appointments')
    op.drop_table('appointments')
    
    op.drop_index(op.f('ix_conversations_customer_phone'), table_name='conversations')
    op.drop_index(op.f('ix_conversations_stylist_id'), table_name='conversations')
    op.drop_table('conversations')
    
    op.drop_index(op.f('ix_stylists_email'), table_name='stylists')
    op.drop_table('stylists')
