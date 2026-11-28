from types import SimpleNamespace

from pms_app.blueprints.billing import routes as billing_routes
from pms_app.models.stripe_webhook_event import StripeWebhookEvent


class _Webhook:
    event = None

    @classmethod
    def construct_event(cls, **kwargs):
        return cls.event


def _fake_stripe(monkeypatch, event):
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_for_unit_tests")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_test_for_unit_tests")
    fake = SimpleNamespace(Webhook=_Webhook, api_key=None)
    _Webhook.event = event
    monkeypatch.setattr(billing_routes, "stripe", fake)


def test_stripe_webhook_is_idempotent_for_duplicate_events(client, db_session, monkeypatch):
    event = {
        "id": "evt_test_idempotent_001",
        "type": "product.created",
        "data": {"object": {"id": "prod_test"}},
    }
    _fake_stripe(monkeypatch, event)

    first = client.post("/billing/webhook", data=b"{}")
    second = client.post("/billing/webhook", data=b"{}")

    assert first.status_code == 200
    assert second.status_code == 200
    receipt = StripeWebhookEvent.query.filter_by(event_id=event["id"]).one()
    assert receipt.status == "processed"
    assert receipt.processed_at is not None


def test_stripe_webhook_returns_retryable_error_when_processing_fails(client, db_session, monkeypatch):
    event = {
        "id": "evt_test_failure_001",
        "type": "checkout.session.completed",
        "data": {"object": {"subscription": "sub_missing_metadata", "metadata": {}}},
    }
    _fake_stripe(monkeypatch, event)

    response = client.post("/billing/webhook", data=b"{}")

    assert response.status_code == 500
    receipt = StripeWebhookEvent.query.filter_by(event_id=event["id"]).one()
    assert receipt.status == "failed"
    assert "user_id" in (receipt.error or "")
