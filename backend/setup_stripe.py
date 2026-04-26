"""
ListingBot — Stripe Setup Script

Extracts IDs from the "Billing for LLM tokens" Pricing Plan you created in
the Dashboard, and writes them to .env. No Stripe objects need to be created
manually — the Pricing Plan handles all billing configuration.

  2. Extract IDs from the "Billing for LLM tokens" Pricing Plan you created in
     the Dashboard, and write them to .env.

     Dashboard steps (do this first):
       Dashboard → Billing → Pricing Plans → Create pricing plan
         → "Billing for LLM tokens" → select Claude Sonnet 4.6 → set markup → Save
     Then run this script.

Usage:
  python setup_stripe.py

Safe to re-run — checks existing IDs in .env before creating new objects.
"""

import os
import re
import sys

import requests
import stripe
from dotenv import dotenv_values, load_dotenv

ENV_FILE = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(ENV_FILE)
env_values = dotenv_values(ENV_FILE)

stripe.api_key = os.environ.get("STRIPE_SECRET_KEY")

if not stripe.api_key or not stripe.api_key.startswith("sk_"):
    sys.exit("❌  STRIPE_SECRET_KEY not set in .env — copy .env.example → .env and add your key")

mode = "TEST" if "test" in stripe.api_key else "LIVE"
print(f"✓  Connected to Stripe ({mode} mode)\n")


# ── v2 API helpers ─────────────────────────────────────────────────────────────

V2_BASE = "https://api.stripe.com/v2"
V2_HEADERS = {
    "Authorization": f"Bearer {stripe.api_key}",
    "Stripe-Version": "2026-04-22.preview",
    "Content-Type": "application/json",
}

def v2_post(path: str, data: dict = None) -> dict:
    resp = requests.post(f"{V2_BASE}{path}", headers=V2_HEADERS, json=data or {})
    if not resp.ok:
        raise Exception(f"v2 POST {path} → {resp.status_code}: {resp.text[:300]}")
    return resp.json()

def v2_get(path: str) -> dict:
    resp = requests.get(f"{V2_BASE}{path}", headers=V2_HEADERS)
    if not resp.ok:
        raise Exception(f"v2 GET {path} → {resp.status_code}: {resp.text[:300]}")
    return resp.json()


# ── Pricing Plan (v2) — extract from Dashboard ───────────────────────────────
# The "Billing for LLM tokens" Pricing Plan should already exist in your Dashboard.
# This section finds it, extracts the IDs, and writes them to .env.
#
# If you haven't created it yet:
#   Dashboard → Billing → Pricing Plans → Create → "Billing for LLM tokens"
#   → select Claude Sonnet 4.6 → set your markup % → Save

LLM_BILLING_METER_EVENT = "token-billing-tokens"  # Stripe's fixed event name for LLM billing

# The model used on Bedrock — must match an entry in your Pricing Plan.
# Reads from STRIPE_BILLING_MODEL env var so it stays in sync with app.py.
TARGET_MODEL = os.environ.get("STRIPE_BILLING_MODEL", "anthropic/claude-sonnet-4.6")

print("Looking for 'Billing for LLM tokens' Pricing Plan...")

# If already configured, just verify it's still there
existing_plan_id = env_values.get("STRIPE_PRICING_PLAN_ID")
if existing_plan_id:
    try:
        plan = v2_get(f"/billing/pricing_plans/{existing_plan_id}")
        print(f"  (exists) '{plan['display_name']}' — {plan['id']}")
        selected_plan = plan
    except Exception:
        print("  Saved plan ID no longer valid, searching for a new one...")
        existing_plan_id = None
        selected_plan = None
else:
    selected_plan = None

if not selected_plan:
    # Fetch all plans and filter to LLM billing ones
    all_plans = v2_get("/billing/pricing_plans").get("data", [])

    llm_plans = []
    for p in all_plans:
        if not p.get("live_version"):
            continue  # skip inactive plans
        components = v2_get(f"/billing/pricing_plans/{p['id']}/components").get("data", [])
        for c in components:
            if c["type"] == "rate_card":
                rc_id = c["rate_card"]["id"]
                rates = v2_get(f"/billing/rate_cards/{rc_id}/rates").get("data", [])
                for r in rates:
                    mi_id = r.get("metered_item", {}).get("id") if isinstance(r.get("metered_item"), dict) else r.get("metered_item")
                    if mi_id:
                        mi = v2_get(f"/billing/metered_items/{mi_id}")
                        if mi.get("meter") and LLM_BILLING_METER_EVENT in str(
                            stripe.billing.Meter.retrieve(mi["meter"]).event_name
                        ):
                            llm_plans.append(p)
                            break
                if p in llm_plans:
                    break

    if not llm_plans:
        print()
        print("  ❌  No 'Billing for LLM tokens' pricing plans found.")
        print()
        print("  Create one in the Dashboard first:")
        print("    Dashboard → Billing → Pricing Plans → Create pricing plan")
        print("    → Select 'Billing for LLM tokens' → choose Claude Sonnet 4.6")
        print("    → Set your markup % → Save and activate")
        print()
        sys.exit(1)

    if len(llm_plans) == 1:
        selected_plan = llm_plans[0]
        print(f"  Found: '{selected_plan['display_name']}' — {selected_plan['id']}")
    else:
        print(f"\n  Found {len(llm_plans)} LLM billing plans. Choose one:\n")
        for i, p in enumerate(llm_plans):
            print(f"    [{i + 1}] {p['display_name']} — {p['id']} ({p['currency'].upper()})")
        print()
        choice = input("  Enter number: ").strip()
        try:
            selected_plan = llm_plans[int(choice) - 1]
        except (ValueError, IndexError):
            sys.exit("Invalid choice.")
        print(f"  Selected: '{selected_plan['display_name']}'")

print()


# ── Extract metered item IDs for Claude Sonnet 4.6 ────────────────────────────
# Find the input and output metered items for our target model.
# These IDs go into .env so app.py can reference them if needed,
# but most importantly we confirm the model string for self-reporting.

print(f"Extracting metered items for {TARGET_MODEL}...")

input_item_id = None
output_item_id = None
input_rate = None   # cents per token — extracted from the Pricing Plan's rate card
output_rate = None

components = v2_get(f"/billing/pricing_plans/{selected_plan['id']}/components").get("data", [])
for c in components:
    if c["type"] != "rate_card":
        continue
    rc_id = c["rate_card"]["id"]
    rates = v2_get(f"/billing/rate_cards/{rc_id}/rates").get("data", [])
    for r in rates:
        mi_id = r.get("metered_item", {}).get("id") if isinstance(r.get("metered_item"), dict) else r.get("metered_item")
        if not mi_id:
            continue
        mi = v2_get(f"/billing/metered_items/{mi_id}")
        segments = {s["dimension"]: s["value"] for s in mi.get("meter_segment_conditions", [])}
        if segments.get("model") != TARGET_MODEL:
            continue
        token_type = segments.get("token_type")
        rate_value = r.get("unit_amount")  # cents per token from the Pricing Plan
        if token_type == "input":
            input_item_id = mi_id
            input_rate = rate_value
            print(f"  Input  tokens: {mi['display_name']} @ {rate_value}¢/token")
        elif token_type == "output":
            output_item_id = mi_id
            output_rate = rate_value
            print(f"  Output tokens: {mi['display_name']} @ {rate_value}¢/token")

if not input_item_id or not output_item_id:
    print()
    print(f"  ❌  Could not find input/output metered items for {TARGET_MODEL}")
    print(f"  Make sure your pricing plan includes {TARGET_MODEL}")
    sys.exit(1)

print()


# ── Write all IDs to .env ─────────────────────────────────────────────────────

def update_env(path: str, updates: dict):
    if os.path.exists(path):
        with open(path) as f:
            content = f.read()
    else:
        content = ""
    for key, value in updates.items():
        pattern = rf"^{re.escape(key)}=.*$"
        line = f"{key}={value}"
        if re.search(pattern, content, flags=re.MULTILINE):
            content = re.sub(pattern, line, content, flags=re.MULTILINE)
        else:
            content += f"\n{line}"
    with open(path, "w") as f:
        f.write(content)


ids_to_write = {
    # Pricing Plan
    "STRIPE_PRICING_PLAN_ID": selected_plan["id"],
    "STRIPE_PRICING_PLAN_VERSION": selected_plan.get("live_version", ""),
    # LLM token billing — for reference only, not read by app.py
    # The model string and event name are constants in app.py alongside the Bedrock call
    "STRIPE_METERED_ITEM_INPUT": input_item_id,   # reference: which metered item handles input
    "STRIPE_METERED_ITEM_OUTPUT": output_item_id, # reference: which metered item handles output
}

update_env(ENV_FILE, ids_to_write)
print("✓  IDs written to .env\n")


# ── Summary ───────────────────────────────────────────────────────────────────

print("─" * 55)
for key, value in ids_to_write.items():
    print(f"  {key}={value}")
print("─" * 55)
print()
print("Self-reporting usage in app.py:")
print(f"  event_name:  {LLM_BILLING_METER_EVENT}")
print(f"  model:       {TARGET_MODEL}")
print(f"  token_type:  input | output")
print()
print("Next steps:")
print("  1. Register your Lambda Function URL as a Stripe webhook endpoint:")
print("     Dashboard → Developers → Webhooks → Add endpoint")
print("     Events: checkout.session.completed, payment_intent.payment_failed")
print("     Paste the signing secret into .env as STRIPE_WEBHOOK_SECRET")
print()
print("  2. Run the tests:")
print("     pytest tests/ -v")
print()
print("  3. Enable Adaptive Pricing in Dashboard → Settings → Pricing")
