"""Persist Stripe webhook event ids for idempotent processing."""
from __future__ import annotations

from datetime import datetime

from pms_app.extensions import db


class StripeWebhookEvent(db.Model):
    __tablename__ = "stripe_webhook_events"

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.String(255), nullable=False, unique=True, index=True)
    event_type = db.Column(db.String(120), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="processing", index=True)
    error = db.Column(db.Text, nullable=True)
    received_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    processed_at = db.Column(db.DateTime, nullable=True)

    __table_args__ = (
        db.CheckConstraint(
            "status in ('processing', 'processed', 'failed')",
            name="ck_stripe_webhook_events_status",
        ),
    )
