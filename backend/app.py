"""
ListingBot — Lambda Handler (Stripe Billing Module)

Routes:
  GET  /balance      → real-time balance from Stripe CreditBalanceSummary
  POST /checkout     → creates a Stripe Checkout session for a balance top-up
  POST /webhook      → handles Stripe webhook events (Credit Grant on payment)
  POST /generate     → AI listing generation + Stripe Meters usage reporting
  POST /auto-reload  → saves auto-reload preferences
  GET  /listings     → returns the user's saved listings

Stripe is the single source of truth for billing. DynamoDB stores only user
data (customer ID, payment method, preferences) — no balance tracking.

Stripe APIs used:
  - Checkout Sessions       purchase flow, saves card with setup_future_usage
  - Credit Grants API       issue balance after top-up
  - Billing Meters API      report token usage per listing (input + output)
  - CreditBalanceSummary    real-time balance query (gates the Generate button)
  - PaymentIntents          off-session auto-reload charges
  - v2 Pricing Plans        Rate Card subscription — routes meter events to Credit Grant
"""

import json
import os
import random
import uuid
from datetime import datetime, timezone

import boto3
import requests
import stripe
from boto3.dynamodb.conditions import Key

# ── Stripe ────────────────────────────────────────────────────────────────────
stripe.api_key = os.environ.get("STRIPE_SECRET_KEY")

# ── DynamoDB (user data only — no billing state) ──────────────────────────────
dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ.get("DYNAMODB_TABLE", "listingbot-users"))
listings_table = dynamodb.Table(os.environ.get("DYNAMODB_LISTINGS_TABLE", "listingbot-listings"))

# ── Bedrock ───────────────────────────────────────────────────────────────────
bedrock = boto3.client("bedrock-runtime")

# ── Constants ─────────────────────────────────────────────────────────────────

TOPUP_MIN_CENTS = 100    # $1.00 minimum top-up
TOPUP_MAX_CENTS = 50000  # $500.00 maximum top-up

# Stripe's fixed event name for LLM billing
STRIPE_TOKEN_METER_EVENT = "token-billing-tokens"

# Bedrock model — both env vars must be updated together if changing models.
# If you change models, also update TARGET_MODEL in setup_stripe.py and re-run it.
BEDROCK_MODEL_ID     = os.environ.get("BEDROCK_MODEL_ID",     "us.anthropic.claude-sonnet-4-6-20250929-v1:0")
STRIPE_BILLING_MODEL = os.environ.get("STRIPE_BILLING_MODEL", "anthropic/claude-sonnet-4.6")

CORS_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": os.environ.get("FRONTEND_URL", "*"),
    "Access-Control-Allow-Headers": "Content-Type,Authorization,X-User-Id",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}

# ── v2 API helpers ────────────────────────────────────────────────────────────

V2_BASE = "https://api.stripe.com/v2"

def _v2_headers() -> dict:
    return {
        "Authorization": f"Bearer {stripe.api_key}",
        "Stripe-Version": "2026-04-22.preview",
        "Content-Type": "application/json",
    }

def v2_post(path: str, data: dict | None = None) -> dict:
    resp = requests.post(f"{V2_BASE}{path}", headers=_v2_headers(), json=data or {})
    resp.raise_for_status()
    return resp.json()

def v2_get(path: str) -> dict:
    resp = requests.get(f"{V2_BASE}{path}", headers=_v2_headers())
    resp.raise_for_status()
    return resp.json()


# ═════════════════════════════════════════════════════════════════════════════
# Lambda entry point
# ═════════════════════════════════════════════════════════════════════════════

def handler(event, context):
    path = event.get("rawPath", "/")
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")

    if method == "OPTIONS":
        return {"statusCode": 200, "headers": CORS_HEADERS, "body": ""}

    try:
        if path == "/balance" and method == "GET":
            body = handle_balance(event)
        elif path == "/checkout" and method == "POST":
            body = handle_checkout(event)
        elif path == "/webhook" and method == "POST":
            return handle_webhook(event)
        elif path == "/generate" and method == "POST":
            body = handle_generate(event)
        elif path == "/auto-reload" and method == "POST":
            body = handle_auto_reload(event)
        elif path == "/listings" and method == "GET":
            body = handle_list_listings(event)
        else:
            return {"statusCode": 404, "headers": CORS_HEADERS,
                    "body": json.dumps({"error": "Not found"})}

        return {"statusCode": 200, "headers": CORS_HEADERS, "body": json.dumps(body)}

    except AuthError as e:
        return {"statusCode": 401, "headers": CORS_HEADERS,
                "body": json.dumps({"error": str(e)})}
    except ValueError as e:
        return {"statusCode": 400, "headers": CORS_HEADERS,
                "body": json.dumps({"error": str(e)})}
    except Exception as e:
        print(f"Unhandled error: {type(e).__name__}: {e}")
        return {"statusCode": 500, "headers": CORS_HEADERS,
                "body": json.dumps({"error": "Internal server error"})}


# ═════════════════════════════════════════════════════════════════════════════
# Auth
# ═════════════════════════════════════════════════════════════════════════════

class AuthError(Exception):
    pass


def get_user_id(event):
    """
    TODO (AWS Module): Replace with real Cognito JWT verification:
      1. Extract Authorization header
      2. Verify JWT against your Cognito User Pool's JWKS endpoint
      3. Return payload["sub"]
    """
    user_id = (event.get("headers") or {}).get("x-user-id")
    if not user_id:
        raise AuthError("Missing authentication")
    return user_id


# ═════════════════════════════════════════════════════════════════════════════
# DynamoDB helpers (user data only)
# ═════════════════════════════════════════════════════════════════════════════

def get_user(user_id: str) -> dict:
    try:
        result = table.get_item(Key={"userId": user_id})
        return result.get("Item", {})
    except Exception as e:
        print(f"DynamoDB get_user error: {e}")
        return {}


def get_user_by_stripe_customer_id(customer_id: str) -> dict | None:
    try:
        result = table.query(
            IndexName="stripeCustomerId-index",
            KeyConditionExpression=Key("stripeCustomerId").eq(customer_id),
        )
        items = result.get("Items", [])
        return items[0] if items else None
    except Exception as e:
        print(f"DynamoDB lookup by customer error: {e}")
        return None


def update_user(user_id: str, updates: dict):
    parts, names, values = [], {}, {}
    for k, v in updates.items():
        names[f"#k_{k}"] = k
        values[f":v_{k}"] = v
        parts.append(f"#k_{k} = :v_{k}")
    table.update_item(
        Key={"userId": user_id},
        UpdateExpression="SET " + ", ".join(parts),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


# ═════════════════════════════════════════════════════════════════════════════
# GET /balance
# ═════════════════════════════════════════════════════════════════════════════

def handle_balance(event):
    """
    Returns the customer's balance directly from Stripe CreditBalanceSummary.
    Stripe is the single source of truth — no local balance tracking needed.
    Balance updates within seconds of meter events being processed.
    """
    user_id = get_user_id(event)
    user = get_user(user_id)
    customer_id = user.get("stripeCustomerId")

    if not customer_id:
        return {"balance": 0}

    return {"balance": get_stripe_balance_cents(customer_id)}


def get_stripe_balance_cents(customer_id: str) -> int:
    """Fetches the customer's available credit balance from Stripe in cents."""
    try:
        summary = stripe.billing.CreditBalanceSummary.retrieve(
            customer=customer_id,
            filter={
                "type": "applicability_scope",
                "applicability_scope": {"price_type": "metered"},
            },
        )
        if summary.balances:
            monetary = summary.balances[0].available_balance.monetary
            return monetary.value if monetary else 0
        return 0
    except Exception as e:
        print(f"CreditBalanceSummary error for {customer_id}: {e}")
        return 0


# ═════════════════════════════════════════════════════════════════════════════
# POST /checkout
# ═════════════════════════════════════════════════════════════════════════════

def handle_checkout(event):
    """
    Creates a Stripe Checkout session for a balance top-up.

    price_data creates the charge inline — no pre-created Products needed.
    setup_future_usage saves the card for future auto-reload charges.
    adaptive_pricing shows local APAC currency automatically.
    """
    user_id = get_user_id(event)
    body = json.loads(event.get("body") or "{}")
    amount_cents = int(body.get("amount_cents", 0))

    if amount_cents < TOPUP_MIN_CENTS:
        raise ValueError(f"Minimum top-up is ${TOPUP_MIN_CENTS / 100:.2f}")
    if amount_cents > TOPUP_MAX_CENTS:
        raise ValueError(f"Maximum top-up is ${TOPUP_MAX_CENTS / 100:.2f}")

    customer_id = _get_or_create_stripe_customer(user_id)
    frontend_url = os.environ.get("FRONTEND_URL", "http://localhost:5173")

    session = stripe.checkout.Session.create(
        mode="payment",
        customer=customer_id,
        line_items=[{
            "price_data": {
                "currency": "usd",
                "unit_amount": amount_cents,
                "product_data": {"name": "ListingBot Balance Top-up"},
            },
            "quantity": 1,
        }],
        success_url=f"{frontend_url}/buy-credits?success=true&session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{frontend_url}/buy-credits?cancelled=true",
        adaptive_pricing={"enabled": True},
        payment_method_options={"card": {"setup_future_usage": "off_session"}},
        metadata={"amount_cents": str(amount_cents), "user_id": user_id},
    )

    return {"url": session.url, "sessionId": session.id}


def _get_or_create_stripe_customer(user_id: str) -> str:
    """Returns the Stripe Customer ID, creating and subscribing if new."""
    user = get_user(user_id)
    customer_id = user.get("stripeCustomerId")

    if customer_id:
        return customer_id

    customer = stripe.Customer.create(metadata={"cognitoUserId": user_id})
    _subscribe_to_pricing_plan(customer.id)

    update_user(user_id, {
        "stripeCustomerId": customer.id,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    })
    return customer.id


def _subscribe_to_pricing_plan(customer_id: str):
    """
    Subscribes a new customer to the Pricing Plan via the v2 API.
    This connects their meter events to the Credit Grant for billing.
    """
    pricing_plan_id = os.environ.get("STRIPE_PRICING_PLAN_ID")

    if not pricing_plan_id:
        print("Pricing Plan not configured — skipping subscription")
        return

    try:
        profile = v2_post("/billing/profiles", {"customer": customer_id})
        cadence = v2_post("/billing/cadences", {
            "payer": {"billing_profile": profile["id"]},
            "billing_cycle": {"type": "month", "interval_count": 1},
        })
        pricing_plan_version = os.environ.get("STRIPE_PRICING_PLAN_VERSION", "")
        intent = v2_post("/billing/intents", {
            "currency": "usd",
            "cadence": cadence["id"],
            "actions": [{
                "type": "subscribe",
                "subscribe": {
                    "type": "pricing_plan_subscription_details",
                    "pricing_plan_subscription_details": {
                        "pricing_plan": pricing_plan_id,
                        "pricing_plan_version": pricing_plan_version,
                    },
                },
            }],
        })
        intent = v2_post(f"/billing/intents/{intent['id']}/reserve", {})
        intent = v2_post(f"/billing/intents/{intent['id']}/commit", {})
        print(f"Subscribed {customer_id} to Pricing Plan")
    except Exception as e:
        print(f"Pricing Plan subscription failed for {customer_id}: {e}")


# ═════════════════════════════════════════════════════════════════════════════
# POST /webhook
# ═════════════════════════════════════════════════════════════════════════════

def handle_webhook(event):
    """
    Handles Stripe webhook events.

    checkout.session.completed  → issue Credit Grant
    payment_intent.payment_failed → notify user (log for now)
    """
    payload = event.get("body", "")
    sig_header = (event.get("headers") or {}).get("stripe-signature", "")
    webhook_secret = os.environ.get("STRIPE_WEBHOOK_SECRET")

    try:
        webhook_event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
    except stripe.SignatureVerificationError:
        print("Webhook signature verification failed")
        return {"statusCode": 400, "body": json.dumps({"error": "Invalid signature"})}
    except Exception as e:
        print(f"Webhook parse error: {e}")
        return {"statusCode": 400, "body": json.dumps({"error": "Bad request"})}

    event_type = webhook_event["type"]
    print(f"Webhook received: {event_type} — {webhook_event['id']}")

    if event_type == "checkout.session.completed":
        _on_checkout_completed(webhook_event["data"]["object"])
    elif event_type == "payment_intent.payment_failed":
        _on_payment_failed(webhook_event["data"]["object"])

    return {"statusCode": 200, "body": json.dumps({"received": True})}


def _field(obj, key, default=None):
    """Get a field from a Stripe v15 typed object or a plain dict."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    val = getattr(obj, key, None)
    return default if val is None else val


def _on_checkout_completed(session):
    """Issues a Credit Grant after successful payment."""
    customer_id: str | None = _field(session, "customer")
    if not customer_id:
        return

    raw_meta = _field(session, "metadata") or {}
    metadata: dict = getattr(raw_meta, "to_dict", lambda: raw_meta)()
    amount_cents = int(metadata.get("amount_cents", 0))
    currency = _field(session, "currency", "usd")

    if amount_cents == 0:
        return

    user = get_user_by_stripe_customer_id(customer_id)
    if not user:
        print(f"No user found for customer {customer_id}")
        return

    user_id = user["userId"]

    # Issue Credit Grant — this is what Stripe's Pricing Plan draws down
    # Grant = exactly what the customer paid, so billing matches perfectly
    credit_grant = stripe.billing.CreditGrant.create(
        customer=customer_id,
        amount={"type": "monetary", "monetary": {"currency": currency, "value": amount_cents}},
        applicability_config={"scope": {"price_type": "metered"}},
        category="paid",
        metadata={"user_id": user_id},
    )
    print(f"Credit Grant: {credit_grant.id} — ${amount_cents / 100:.2f}")

    # Save payment method for auto-reload
    payment_intent_id = _field(session, "payment_intent")
    if payment_intent_id:
        try:
            pi = stripe.PaymentIntent.retrieve(payment_intent_id)
            if pi.payment_method:
                update_user(user_id, {"stripePaymentMethodId": pi.payment_method})
        except Exception as e:
            print(f"Failed to save payment method: {e}")


def _on_payment_failed(payment_intent):
    customer_id = payment_intent.get("customer")
    error = (payment_intent.get("last_payment_error") or {}).get("message", "unknown")
    print(f"Payment failed for customer {customer_id}: {error}")
    # TODO: send notification email via Amazon SES


# ═════════════════════════════════════════════════════════════════════════════
# POST /generate
# ═════════════════════════════════════════════════════════════════════════════

def handle_generate(event):
    """
    Generates an AI listing via Amazon Bedrock, then reports usage to Stripe.

    Flow:
    1. Check Stripe CreditBalanceSummary — reject if no balance
    2. If auto-reload enabled and balance < threshold — charge saved card first
    3. Call Bedrock → get listing + token counts
    4. Report two meter events to Stripe (input + output tokens)
       Stripe draws down the Credit Grant via the Pricing Plan
    """
    user_id = get_user_id(event)
    body = json.loads(event.get("body") or "{}")
    description = body.get("description", "").strip()
    style = body.get("style", "Professional")

    if not description:
        raise ValueError("description is required")

    user = get_user(user_id)
    customer_id = user.get("stripeCustomerId")

    # ── Check Stripe balance ──────────────────────────────────────────────────
    balance_cents = get_stripe_balance_cents(customer_id) if customer_id else 0

    # Auto-reload: if enabled and balance is below threshold, top up first
    auto_reload = user.get("autoReload") or {}
    if customer_id and auto_reload.get("enabled") and balance_cents < auto_reload.get("threshold", 100):
        try:
            _trigger_auto_reload(user_id, user, auto_reload)
            balance_cents = get_stripe_balance_cents(customer_id)  # re-check after reload
        except Exception as e:
            print(f"Auto-reload failed (non-fatal): {e}")

    if balance_cents <= 0:
        return {
            "error": "insufficient_balance",
            "balance": 0,
            "message": "Your balance is too low. Please top up to continue.",
        }

    # ── Bedrock call ──────────────────────────────────────────────────────────
    # TODO (AWS Module): Replace stub with real Bedrock call:
    #
    # response = bedrock.invoke_model(
    #     modelId=BEDROCK_MODEL_ID,
    #     contentType="application/json",
    #     accept="application/json",
    #     body=json.dumps({
    #         "anthropic_version": "bedrock-2023-05-31",
    #         "max_tokens": 2048,
    #         "system": "You are ListingBot...",  # TODO: add your system prompt
    #         "messages": [{"role": "user", "content": description}],
    #     }),
    # )
    # result = json.loads(response["body"].read())
    # listing = json.loads(result["content"][0]["text"])
    # input_tokens  = result["usage"]["input_tokens"]
    # output_tokens = result["usage"]["output_tokens"]

    print(f"Generating {style} listing for: {description[:60]}")
    listing = FAKE_LISTING
    token_count = random.randint(300, 800)

    # ── Stripe Meters API ─────────────────────────────────────────────────────
    # Report input and output tokens separately — Stripe routes each to the
    # correct metered item and draws down the Credit Grant at the right rate.
    # Dashboard → Billing → Meters → token-billing-tokens shows the split.
    if customer_id:
        for token_count_val, token_type in [
            (token_count, "input"),   # TODO (AWS): use real input_tokens
            (token_count, "output"),  # TODO (AWS): use real output_tokens
        ]:
            try:
                me = stripe.billing.MeterEvent.create(
                    event_name=STRIPE_TOKEN_METER_EVENT,
                    payload={
                        "stripe_customer_id": customer_id,
                        "value": str(token_count_val),
                        "model": STRIPE_BILLING_MODEL,
                        "token_type": token_type,
                    },
                )
                print(f"Meter event ({token_type}): {me.identifier} — {token_count_val} tokens")
            except Exception as e:
                print(f"Meter event ({token_type}) failed (non-fatal): {e}")

    listing_id = _save_listing(user_id, description, listing)

    return {
        "listingId": listing_id,
        "listing": listing,
        "balanceCents": balance_cents,  # pre-generation balance (Stripe updates async)
    }


# ═════════════════════════════════════════════════════════════════════════════
# POST /auto-reload
# ═════════════════════════════════════════════════════════════════════════════

def handle_auto_reload(event):
    """
    Saves auto-reload preferences to DynamoDB.
    When enabled, handle_generate checks balance before each listing and
    charges the saved card if it drops below the threshold.
    """
    user_id = get_user_id(event)
    body = json.loads(event.get("body") or "{}")

    enabled = bool(body.get("enabled", False))
    threshold = int(body.get("threshold", 100))   # cents, e.g. 100 = $1.00
    reload_cents = int(body.get("reloadCents", 1000))  # cents, e.g. 1000 = $10.00

    if reload_cents < TOPUP_MIN_CENTS:
        raise ValueError(f"Minimum reload amount is ${TOPUP_MIN_CENTS / 100:.2f}")

    settings = {"enabled": enabled, "threshold": threshold, "reloadCents": reload_cents}
    update_user(user_id, {"autoReload": settings})
    return {"success": True, "autoReload": settings}


# ═════════════════════════════════════════════════════════════════════════════
# GET /listings
# ═════════════════════════════════════════════════════════════════════════════

def handle_list_listings(event):
    user_id = get_user_id(event)
    try:
        result = listings_table.query(
            KeyConditionExpression=Key("userId").eq(user_id),
            ScanIndexForward=False,
            Limit=20,
        )
        return {"listings": result.get("Items", [])}
    except Exception as e:
        print(f"Error fetching listings: {e}")
        return {"listings": []}


# ═════════════════════════════════════════════════════════════════════════════
# Auto-reload (off-session charge)
# ═════════════════════════════════════════════════════════════════════════════

def _trigger_auto_reload(user_id: str, user: dict, auto_reload: dict):
    """
    Charges the saved card off-session and issues a new Credit Grant.
    Called from handle_generate when balance drops below threshold.
    off_session=True means no customer interaction required.
    """
    payment_method_id = user.get("stripePaymentMethodId")
    customer_id = user.get("stripeCustomerId")

    if not payment_method_id or not customer_id:
        print(f"Auto-reload skipped: no saved payment method for {user_id}")
        return

    amount_cents = int(auto_reload.get("reloadCents", 1000))

    pi = stripe.PaymentIntent.create(
        amount=amount_cents,
        currency="usd",
        customer=customer_id,
        payment_method=payment_method_id,
        confirm=True,
        off_session=True,
        metadata={"trigger": "auto_reload", "user_id": user_id},
    )

    if pi.status == "succeeded":
        stripe.billing.CreditGrant.create(
            customer=customer_id,
            amount={"type": "monetary", "monetary": {"currency": "usd", "value": amount_cents}},
            applicability_config={"scope": {"price_type": "metered"}},
            category="paid",
            metadata={"source": "auto_reload", "user_id": user_id},
        )
        print(f"Auto-reload: +${amount_cents / 100:.2f} for {user_id}")
    else:
        print(f"Auto-reload PaymentIntent status: {pi.status} for {user_id}")


# ═════════════════════════════════════════════════════════════════════════════
# Helpers
# ═════════════════════════════════════════════════════════════════════════════

def _save_listing(user_id: str, description: str, listing: dict) -> str:
    listing_id = str(uuid.uuid4())
    try:
        listings_table.put_item(Item={
            "userId": user_id,
            "listingId": listing_id,
            "description": description,
            "listing": listing,
            "createdAt": datetime.now(timezone.utc).isoformat(),
        })
    except Exception as e:
        print(f"Failed to save listing: {e}")
    return listing_id


FAKE_LISTING = {
    "title": "PureSound Pro X — Premium Wireless Noise-Cancelling Headphones",
    "description": (
        "The PureSound Pro X delivers uncompromising audio performance with "
        "industry-leading noise cancellation."
    ),
    "features": [
        "30-hour battery life with 10-minute fast-charge",
        "3-level active noise cancellation + transparency mode",
        "Bluetooth 5.3 multipoint pairing — connect 2 devices simultaneously",
        "Ultra-soft memory foam ear cushions for all-day comfort",
        "Voice assistant support: Alexa, Google Assistant, Siri",
    ],
    "priceRange": "$149.99 – $179.99",
    "targetAudience": "Business professionals, remote workers, and frequent travellers aged 28–45",
    "keywords": ["wireless headphones", "noise cancelling", "bluetooth audio", "premium sound"],
}
