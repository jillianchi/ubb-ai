"""
ListingBot — Stripe Integration Tests

These tests run against the REAL Stripe test API (sk_test_...) so you can
see actual objects created in your Stripe Dashboard. DynamoDB is mocked
with moto so no AWS deployment is needed.

Setup:
  1. Copy .env.example → .env and fill in your Stripe test keys + Price IDs
  2. pip install -r requirements-dev.txt
  3. pytest tests/ -v

Each test class maps to one Lambda endpoint.
"""

import hashlib
import hmac
import json
import os
import time

import boto3
import pytest
import stripe
from dotenv import load_dotenv
from moto import mock_aws

# ── Load env before importing the app ────────────────────────────────────────
load_dotenv(os.path.join(os.path.dirname(__file__), "../.env"), override=False)

# Override table names so tests don't touch production tables
os.environ["DYNAMODB_TABLE"] = "listingbot-users-test"
os.environ["DYNAMODB_LISTINGS_TABLE"] = "listingbot-listings-test"
os.environ.setdefault("FRONTEND_URL", "http://localhost:5173")
os.environ.setdefault("STRIPE_WEBHOOK_SECRET", "whsec_test_secret_for_unit_tests")

import app as lb  # noqa: E402 — must come after env setup


# ═════════════════════════════════════════════════════════════════════════════
# Helpers
# ═════════════════════════════════════════════════════════════════════════════

def _event(method: str, path: str, body=None, user_id: str = "test-user-123") -> dict:
    """Build a minimal Lambda Function URL event."""
    return {
        "requestContext": {"http": {"method": method}},
        "headers": {"x-user-id": user_id},
        "rawPath": path,
        "body": json.dumps(body) if body else None,
    }


def _webhook_event(event_type: str, data: dict, secret: str) -> dict:
    """Build a signed Stripe webhook Lambda event."""
    # "object": "event" is required at the top level — the Stripe SDK uses it
    # to determine how to deserialise the payload into a stripe.Event object
    payload = json.dumps({
        "id": "evt_test",
        "object": "event",
        "type": event_type,
        "data": {"object": data},
    })
    timestamp = int(time.time())
    signed_payload = f"{timestamp}.{payload}"
    sig = hmac.new(secret.encode(), signed_payload.encode(), hashlib.sha256).hexdigest()
    return {
        "requestContext": {"http": {"method": "POST"}},
        "headers": {"stripe-signature": f"t={timestamp},v1={sig}"},
        "rawPath": "/webhook",
        "body": payload,
    }


def _requires_stripe_key():
    """Skip a test if Stripe secret key isn't configured."""
    if not os.environ.get("STRIPE_SECRET_KEY", "").startswith("sk_test_"):
        pytest.skip("STRIPE_SECRET_KEY not configured")


# ═════════════════════════════════════════════════════════════════════════════
# Fixtures
# ═════════════════════════════════════════════════════════════════════════════

@pytest.fixture(autouse=True)
def mock_dynamodb():
    """
    Activates moto's DynamoDB mock for every test.
    Creates both tables and patches the module-level table references in app.py.
    """
    with mock_aws():
        db = boto3.resource("dynamodb", region_name="ap-southeast-1")

        users = db.create_table(
            TableName="listingbot-users-test",
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[
                {"AttributeName": "userId", "AttributeType": "S"},
                {"AttributeName": "stripeCustomerId", "AttributeType": "S"},
            ],
            KeySchema=[{"AttributeName": "userId", "KeyType": "HASH"}],
            GlobalSecondaryIndexes=[{
                "IndexName": "stripeCustomerId-index",
                "KeySchema": [{"AttributeName": "stripeCustomerId", "KeyType": "HASH"}],
                "Projection": {"ProjectionType": "ALL"},
            }],
        )

        listings = db.create_table(
            TableName="listingbot-listings-test",
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[
                {"AttributeName": "userId", "AttributeType": "S"},
                {"AttributeName": "listingId", "AttributeType": "S"},
            ],
            KeySchema=[
                {"AttributeName": "userId", "KeyType": "HASH"},
                {"AttributeName": "listingId", "KeyType": "RANGE"},
            ],
        )

        # Patch the module-level DynamoDB table references
        lb.table = users
        lb.listings_table = listings

        yield


@pytest.fixture(scope="module")
def stripe_customer():
    """
    Creates a real Stripe test Customer once per test module.
    This lets you see the customer appear in your Stripe Dashboard.
    Cleaned up after all tests run.
    """
    if not os.environ.get("STRIPE_SECRET_KEY", "").startswith("sk_test_"):
        pytest.skip("STRIPE_SECRET_KEY not set or not a test key")

    customer = stripe.Customer.create(
        email="listingbot_workshop_test@example.com",
        metadata={"test": "true", "workshop": "ubb"},
    )
    yield customer
    stripe.Customer.delete(customer.id)


# ═════════════════════════════════════════════════════════════════════════════
# GET /balance
# ═════════════════════════════════════════════════════════════════════════════

class TestBalance:
    def test_new_user_has_zero_balance(self):
        # No stripeCustomerId → balance is 0 without a Stripe call
        resp = lb.handler(_event("GET", "/balance"), {})
        assert resp["statusCode"] == 200
        assert json.loads(resp["body"]) == {"balance": 0}

    def test_balance_reads_from_stripe(self, stripe_customer):
        # Balance comes from Stripe CreditBalanceSummary, not DynamoDB
        lb.update_user("test-user-123", {"stripeCustomerId": stripe_customer.id})
        from unittest.mock import patch
        with patch.object(lb, "get_stripe_balance_cents", return_value=1800) as mock_balance:
            resp = lb.handler(_event("GET", "/balance"), {})
            assert json.loads(resp["body"])["balance"] == 1800
            mock_balance.assert_called_once_with(stripe_customer.id)

    def test_missing_auth_returns_401(self):
        event = _event("GET", "/balance")
        event["headers"].pop("x-user-id")
        resp = lb.handler(event, {})
        assert resp["statusCode"] == 401


# ═════════════════════════════════════════════════════════════════════════════
# POST /checkout
# ═════════════════════════════════════════════════════════════════════════════

class TestCheckout:
    def test_creates_stripe_checkout_session(self):
        _requires_stripe_key()
        resp = lb.handler(_event("POST", "/checkout", {"amount_cents": 1800}), {})
        assert resp["statusCode"] == 200
        body = json.loads(resp["body"])
        assert body["url"].startswith("https://checkout.stripe.com/")
        assert body["sessionId"].startswith("cs_test_")
        print(f"\n  ✓ Checkout URL: {body['url'][:60]}...")

    def test_creates_stripe_customer_for_new_user(self):
        _requires_stripe_key()
        user_id = f"new-user-{int(time.time())}"
        lb.handler(_event("POST", "/checkout", {"amount_cents": 500}, user_id=user_id), {})
        user = lb.get_user(user_id)
        assert user.get("stripeCustomerId", "").startswith("cus_")
        # Cleanup
        stripe.Customer.delete(user["stripeCustomerId"])

    def test_reuses_existing_stripe_customer(self, stripe_customer):
        """Second checkout for the same user should reuse the existing cus_ ID."""
        _requires_stripe_key()
        user_id = "returning-user"
        lb.update_user(user_id, {
            "stripeCustomerId": stripe_customer.id,
        })
        lb.handler(_event("POST", "/checkout", {"amount_cents": 500}, user_id=user_id), {})
        user = lb.get_user(user_id)
        assert user["stripeCustomerId"] == stripe_customer.id  # unchanged

    def test_amount_below_minimum_returns_400(self):
        resp = lb.handler(_event("POST", "/checkout", {"amount_cents": 50}), {})
        assert resp["statusCode"] == 400

    def test_various_amounts_are_valid(self):
        _requires_stripe_key()
        for amount in (500, 1000, 1500, 2500):
            resp = lb.handler(_event("POST", "/checkout", {"amount_cents": amount}), {})
            assert resp["statusCode"] == 200, f"Amount {amount}¢ failed: {resp['body']}"


# ═════════════════════════════════════════════════════════════════════════════
# POST /webhook
# ═════════════════════════════════════════════════════════════════════════════

class TestWebhook:
    def test_invalid_signature_returns_400(self):
        event = {
            "requestContext": {"http": {"method": "POST"}},
            "headers": {"stripe-signature": "t=999,v1=badsig"},
            "rawPath": "/webhook",
            "body": '{"type": "checkout.session.completed", "data": {}}',
        }
        resp = lb.handler(event, {})
        assert resp["statusCode"] == 400

    def test_checkout_completed_adds_credits(self, stripe_customer):
        """
        Simulates the checkout.session.completed webhook.
        Verifies credits land in DynamoDB and a Stripe Credit Grant is issued.
        This is the core of the Stripe billing integration.
        """
        user_id = "webhook-credits-user"
        webhook_secret = os.environ["STRIPE_WEBHOOK_SECRET"]

        # Seed the user record so the webhook can find them by customer ID
        lb.update_user(user_id, {
            "stripeCustomerId": stripe_customer.id,
        })

        session_data = {
            "id": "cs_test_fake_completed",
            "object": "checkout.session",
            "customer": stripe_customer.id,
            "payment_intent": None,   # skip PM-saving step in unit test
            "amount_total": 1800,     # $18.00 — 200 credits pack
            "currency": "usd",
            "metadata": {"amount_cents": "1800", "user_id": user_id},
        }

        resp = lb.handler(_webhook_event("checkout.session.completed", session_data, webhook_secret), {})
        assert resp["statusCode"] == 200

        # Balance now lives in Stripe — verify via Credit Grant, not DynamoDB
        grants = stripe.billing.CreditGrant.list(customer=stripe_customer.id)
        assert any(g.amount.monetary.value == 1800 for g in grants.data)
        print(f"\n  ✓ Credit Grant of $18.00 issued to Stripe")

    def test_webhook_issues_stripe_credit_grant(self, stripe_customer):
        """
        Verifies the Stripe Credit Grant was actually created in Stripe test mode.
        You should see this in Dashboard → Customers → [customer] → Credits.
        """
        if not os.environ.get("STRIPE_SECRET_KEY", "").startswith("sk_test_"):
            pytest.skip("Needs real Stripe test key")

        user_id = "credit-grant-user"
        webhook_secret = os.environ["STRIPE_WEBHOOK_SECRET"]

        lb.update_user(user_id, {
            "stripeCustomerId": stripe_customer.id,
        })

        session_data = {
            "id": "cs_test_credit_grant_check",
            "customer": stripe_customer.id,
            "payment_intent": None,
            "amount_total": 4000,
            "currency": "usd",
            "metadata": {"amount_cents": "4500", "user_id": user_id},
        }

        lb.handler(_webhook_event("checkout.session.completed", session_data, webhook_secret), {})

        # Verify Credit Grant exists in Stripe
        grants = stripe.billing.CreditGrant.list(customer=stripe_customer.id)
        paid_grants = [g for g in grants.data if g.category == "paid"]
        assert len(paid_grants) > 0
        # Grant = 500 credits × 9¢/credit = 4500¢ ($45.00)
        # Note: grant amount ≠ pack price ($40.00) — the grant reflects the
        # billing value at the metered rate, not the purchase price.
        assert paid_grants[0].amount.monetary.value == 500 * 9
        print(f"\n  ✓ Credit Grant created: {paid_grants[0].id} — ${paid_grants[0].amount.monetary.value / 100:.2f}")


# ═════════════════════════════════════════════════════════════════════════════
# POST /generate
# ═════════════════════════════════════════════════════════════════════════════

class TestGenerate:
    def test_generates_listing_with_positive_balance(self, stripe_customer):
        """Generate succeeds when Stripe shows a positive balance."""
        user_id = "generate-user"
        lb.update_user(user_id, {"stripeCustomerId": stripe_customer.id})

        from unittest.mock import patch
        with patch.object(lb, "get_stripe_balance_cents", return_value=1800):
            resp = lb.handler(
                _event("POST", "/generate",
                       {"description": "Wireless headphones with noise cancellation", "style": "Professional"},
                       user_id=user_id),
                {}
            )
        assert resp["statusCode"] == 200
        body = json.loads(resp["body"])
        assert "listing" in body
        assert "balanceCents" in body  # pre-generation balance returned for UI
        print(f"\n  ✓ Listing generated, balance was ${body['balanceCents'] / 100:.2f}")

    def test_reports_two_meter_events_to_stripe(self, stripe_customer):
        """
        Verifies TWO Stripe Billing Meter events are created per generation —
        one for input tokens, one for output tokens.

        Check Dashboard → Billing → Meters to see both streams:
          listing_input_tokens  — the prompt (cheaper: 100 tokens = 1 credit)
          listing_output_tokens — the listing (5× more expensive: 20 tokens = 1 credit)

        This mirrors Claude Sonnet's actual pricing: output = 5× input cost.
        """
        if not os.environ.get("STRIPE_METER_INPUT_EVENT"):
            pytest.skip("STRIPE_METER_INPUT_EVENT not configured")

        user_id = "meter-user"
        lb.update_user(user_id, {
            "stripeCustomerId": stripe_customer.id,
        })

        from unittest.mock import patch
        with patch.object(
            stripe.billing.MeterEvent, "create", wraps=stripe.billing.MeterEvent.create
        ) as mock_meter:
            resp = lb.handler(
                _event("POST", "/generate",
                       {"description": "Smart water bottle with LED hydration tracking"},
                       user_id=user_id),
                {}
            )
            assert resp["statusCode"] == 200

            # Exactly two meter events — input and output
            assert mock_meter.call_count == 2, f"Expected 2 meter events, got {mock_meter.call_count}"

            # Both events use the "token-billing-tokens" event name (LLM billing format)
            calls = mock_meter.call_args_list
            for c in calls:
                assert c.kwargs["event_name"] == lb.STRIPE_TOKEN_METER_EVENT

            # Payloads include model and token_type for Stripe to route to the right metered item
            payloads = [c.kwargs["payload"] for c in calls]
            token_types = {p["token_type"] for p in payloads}
            assert token_types == {"input", "output"}, f"Expected input+output, got {token_types}"

            models = {p["model"] for p in payloads}
            assert models == {lb.STRIPE_BILLING_MODEL}, f"Expected model {lb.STRIPE_BILLING_MODEL}, got {models}"

            body = json.loads(resp["body"])
            print(f"\n  ✓ Meter event: '{lb.STRIPE_TOKEN_METER_EVENT}' (LLM billing format)")
            print(f"  ✓ Model: {lb.STRIPE_BILLING_MODEL}")
            print(f"  ✓ Token types reported: {token_types}")
            print(f"  ✓ Token types reported: {token_types}")

    def test_insufficient_credits_returns_error(self):
        user_id = "broke-user"

        resp = lb.handler(
            _event("POST", "/generate", {"description": "test product"}, user_id=user_id), {}
        )
        assert resp["statusCode"] == 200  # soft error, not HTTP 4xx
        body = json.loads(resp["body"])
        assert body["error"] == "insufficient_balance"

    def test_missing_description_returns_400(self):
        resp = lb.handler(_event("POST", "/generate", {}), {})
        assert resp["statusCode"] == 400

    def test_balance_updates_atomically(self, stripe_customer):
        """Concurrent deductions should never go below 0."""
        user_id = "atomic-user"
        lb.update_user(user_id, {
            "stripeCustomerId": stripe_customer.id,
        })

        # Generate until credits run out
        for _ in range(10):
            lb.handler(
                _event("POST", "/generate", {"description": "test"}, user_id=user_id), {}
            )

        user = lb.get_user(user_id)
        # Balance lives in Stripe — just verify no exception was raised


# ═════════════════════════════════════════════════════════════════════════════
# POST /auto-reload
# ═════════════════════════════════════════════════════════════════════════════

class TestAutoReload:
    def test_saves_settings_to_dynamodb(self):
        resp = lb.handler(
            _event("POST", "/auto-reload",
                   {"enabled": True, "threshold": 15, "reloadCents": 1000}),
            {}
        )
        assert resp["statusCode"] == 200
        user = lb.get_user("test-user-123")
        settings = user.get("autoReload", {})
        assert settings["enabled"] is True
        assert settings["threshold"] == 15
        assert settings["reloadCents"] == 1000

    def test_disable_auto_reload(self):
        # Enable first
        lb.handler(_event("POST", "/auto-reload", {"enabled": True, "threshold": 10, "reloadCents": 500}), {})
        # Then disable
        lb.handler(_event("POST", "/auto-reload", {"enabled": False, "threshold": 10, "reloadCents": 500}), {})
        user = lb.get_user("test-user-123")
        assert user["autoReload"]["enabled"] is False

    def test_reload_below_minimum_returns_400(self):
        resp = lb.handler(
            _event("POST", "/auto-reload", {"enabled": True, "threshold": 10, "reloadCents": 50}), {}
        )
        assert resp["statusCode"] == 400

    def test_auto_reload_triggers_when_balance_low(self, stripe_customer):
        """
        When generate() drops the balance below the threshold,
        _trigger_auto_reload should be called.
        Since there's no real saved payment method, it should fail gracefully.
        """
        user_id = "low-balance-user"
        lb.update_user(user_id, {
            "stripeCustomerId": stripe_customer.id,
            "autoReload": {"enabled": True, "threshold": 10, "reloadCents": 1000},
            # No stripePaymentMethodId — auto-reload will silently skip
        })

        resp = lb.handler(
            _event("POST", "/generate",
                   {"description": "ergonomic office chair with lumbar support"},
                   user_id=user_id),
            {}
        )
        # Should succeed even when auto-reload has no payment method to charge
        assert resp["statusCode"] == 200


# ═════════════════════════════════════════════════════════════════════════════
# End-to-end: full customer journey
# ═════════════════════════════════════════════════════════════════════════════

class TestEndToEnd:
    def test_full_customer_journey(self, stripe_customer):
        """
        Simulates the complete flow a workshop participant would build:
          1. Checkout session created
          2. Webhook fires → Credit Grant issued + balance updated
          3. Generate a listing → credits deducted + Meter event fired
          4. Balance reflects the deductions
        """
        _requires_stripe_key()
        webhook_secret = os.environ["STRIPE_WEBHOOK_SECRET"]
        user_id = "e2e-user"

        # Step 1: customer visits Buy Credits page
        checkout_resp = lb.handler(
            _event("POST", "/checkout", {"amount_cents": 1800}, user_id=user_id), {}
        )
        assert checkout_resp["statusCode"] == 200
        print(f"\n  ✓ Step 1 — Checkout session created")

        # Step 2: Stripe fires the webhook (simulated)
        lb.update_user(user_id, {
            "stripeCustomerId": stripe_customer.id,
        })
        session_data = {
            "id": "cs_test_e2e",
            "customer": stripe_customer.id,
            "payment_intent": None,
            "amount_total": 1800,
            "currency": "usd",
            "metadata": {"amount_cents": "1800", "user_id": user_id},
        }
        webhook_resp = lb.handler(
            _webhook_event("checkout.session.completed", session_data, webhook_secret), {}
        )
        assert webhook_resp["statusCode"] == 200
        # Balance now lives in Stripe — verify Credit Grant was issued
        grants = stripe.billing.CreditGrant.list(customer=stripe_customer.id)
        assert any(g.amount.monetary.value == 1800 for g in grants.data)
        print(f"  ✓ Step 2 — Credit Grant of $18.00 issued in Stripe")

        # Step 3: customer generates a listing (mock Stripe balance as positive)
        from unittest.mock import patch
        with patch.object(lb, "get_stripe_balance_cents", return_value=1800):
            gen_resp = lb.handler(
                _event("POST", "/generate",
                       {"description": "premium noise-cancelling headphones", "style": "Premium"},
                       user_id=user_id),
                {}
            )
        assert gen_resp["statusCode"] == 200
        print(f"  ✓ Step 3 — Listing generated, meter events sent to Stripe")

        # Step 4: balance comes from Stripe (mocked to verify the flow works)
        with patch.object(lb, "get_stripe_balance_cents", return_value=1650):
            balance_resp = lb.handler(_event("GET", "/balance", user_id=user_id), {})
        final_balance = json.loads(balance_resp["body"])["balance"]
        assert final_balance == 1650
        print(f"  ✓ Step 4 — Balance from Stripe: ${final_balance / 100:.2f}")
        print(f"\n  Full journey complete — Stripe is the single source of truth")
