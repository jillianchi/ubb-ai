"""
Local test server for ListingBot backend.

Wraps app.py in a simple HTTP server so you can test with curl or a browser
without deploying to AWS. DynamoDB is faked in-memory (resets on restart).

Usage:
  pip install flask moto[dynamodb]
  python local_server.py

Then in another terminal, use the curl commands printed below.
"""

import json
import os
import boto3
from dotenv import load_dotenv
from moto import mock_aws
from flask import Flask, request, jsonify

load_dotenv(".env")

# Tell app.py to use test table names
os.environ["DYNAMODB_TABLE"] = "listingbot-users-local"
os.environ["DYNAMODB_LISTINGS_TABLE"] = "listingbot-listings-local"
os.environ.setdefault("FRONTEND_URL", "http://localhost:5173")

# Start the moto mock BEFORE importing app (so boto3 connections use the mock)
mock = mock_aws()
mock.start()

# Create in-memory DynamoDB tables
db = boto3.resource("dynamodb", region_name="ap-southeast-1")

db.create_table(
    TableName="listingbot-users-local",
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

db.create_table(
    TableName="listingbot-listings-local",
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

# Now import app — it will use the mocked DynamoDB tables
import app as lb

lb.table = db.Table("listingbot-users-local")
lb.listings_table = db.Table("listingbot-listings-local")


# ── Flask server ──────────────────────────────────────────────────────────────

flask_app = Flask(__name__)

DEFAULT_USER = "local-test-user"


def flask_to_lambda(req, path):
    """Convert a Flask request into the Lambda event format that app.handler() expects."""
    body = req.get_data(as_text=True) or None
    return {
        "rawPath": path,
        "requestContext": {"http": {"method": req.method}},
        "headers": {
            "x-user-id": req.headers.get("X-User-Id", DEFAULT_USER),
            "stripe-signature": req.headers.get("Stripe-Signature", ""),
            "content-type": req.headers.get("Content-Type", ""),
        },
        "body": body,
        "queryStringParameters": dict(req.args) or None,
    }


@flask_app.route("/<path:path>", methods=["GET", "POST", "OPTIONS"])
@flask_app.route("/", methods=["GET"])
def proxy(path=""):
    event = flask_to_lambda(request, f"/{path}")
    result = lb.handler(event, {})
    body = result.get("body", "{}")
    status = result.get("statusCode", 200)
    return flask_app.response_class(body, status=status, mimetype="application/json")


# ── Startup message ───────────────────────────────────────────────────────────

def print_instructions():
    user = DEFAULT_USER
    print()
    print("=" * 60)
    print("  ListingBot local server running on http://localhost:3000")
    print("  DynamoDB: in-memory (resets on restart)")
    print("  User ID:  " + user + " (hardcoded for testing)")
    print("=" * 60)
    print()
    print("  Test commands (run in a separate terminal):")
    print()
    print("  1. Check balance:")
    print(f'     curl http://localhost:3000/balance')
    print()
    print("  2. Create a Checkout session (top up $10):")
    print(f'     curl -X POST http://localhost:3000/checkout \\')
    print(f'          -H "Content-Type: application/json" \\')
    print(f'          -d \'{{"amount_cents": 1000}}\'')
    print()
    print("     → Copy the URL from the response and open it in your browser")
    print("     → Pay with test card: 4242 4242 4242 4242  |  any future date  |  any CVC")
    print()
    print("  3. Forward Stripe webhooks (in another terminal):")
    print(f'     stripe listen --forward-to localhost:3000/webhook')
    print()
    print("     → After paying, the webhook fires and your balance updates to $10.00")
    print()
    print("  4. Generate a listing:")
    print(f'     curl -X POST http://localhost:3000/generate \\')
    print(f'          -H "Content-Type: application/json" \\')
    print(f'          -d \'{{"description": "wireless headphones", "style": "Professional"}}\'')
    print()
    print("  5. Check balance again (should be slightly lower after generating):")
    print(f'     curl http://localhost:3000/balance')
    print()
    print("  6. Toggle auto-reload on (reload $10 when balance drops below $1):")
    print(f'     curl -X POST http://localhost:3000/auto-reload \\')
    print(f'          -H "Content-Type: application/json" \\')
    print(f'          -d \'{{"enabled": true, "threshold": 100, "reloadCents": 1000}}\'')
    print()
    print("  Stripe Dashboard: https://dashboard.stripe.com/test/customers")
    print("  Press Ctrl+C to stop the server.")
    print()


if __name__ == "__main__":
    print_instructions()
    flask_app.run(port=3000, debug=False)
