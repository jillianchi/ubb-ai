# ListingBot — Workshop Reference

> **Work in progress** — AI Engineer Conference Singapore, May 2026. Joint AWS + Stripe 90-minute hands-on session.

AI-powered product listing generator built with AWS Bedrock + Stripe usage-based billing.

**Stack:** React (Vite) · Python Lambda · Amazon Bedrock · Amazon Cognito · Amazon DynamoDB · Stripe

**Draft architecture and flow:** https://jillianchi.github.io/ubb-ai/ARCHITECTURE.html

---

## Status and what's next

This repo is the **solution branch** (WIP) — the working reference implementation that participants build toward during the workshop. The delivery sequence is:

```
1. Complete solution (this repo)   ← we are here
   - Replace Bedrock + Cognito stubs (AWS)
   - Wire frontend API calls + end-to-end test (Stripe)
2. Starter branch                  — stripe implementations, keep scaffolding
3. Claude Code spec prompts        — one prompt per workshop step, written against the delta
```

### What's done
- **Stripe billing** — Checkout with saved payment methods, Credit Grants, Billing Meters (input + output tokens), CreditBalanceSummary as balance source of truth, auto-reload via off-session PaymentIntents, v2 Pricing Plans subscription
- **SAM template** — Lambda + DynamoDB (users + listings tables), SSM for Stripe keys
- **`setup_stripe.py`** — extracts Pricing Plan and metered item IDs from Dashboard, writes to `.env`
- **Tests** — 21 passing (moto for DynamoDB, real Stripe test API)
- **Architecture deck** — `ARCHITECTURE.html`, open in browser

### Still needed to complete the solution
- [ ] **Bedrock call** — `handle_generate()` in `app.py` uses a stub (`FAKE_LISTING`); replace with real `bedrock.invoke_model()` call and wire up actual input/output token counts
- [ ] **Cognito JWT** — `get_user_id()` reads a header stub; replace with real JWT verification against Cognito User Pool JWKS
- [ ] **Frontend API calls** — `TopUpSelector`, `ListingForm`, `AutoReloadToggle` have the real calls commented out; uncomment and wire up to the Lambda
- [ ] **Frontend end-to-end test** — run through the full flow (sign up → buy credits → generate listing → auto-reload) against a real deployed Lambda

The frontend is a Stripe deliverable — participants get it pre-built in the starter branch and run it on EC2. Once tested end-to-end, the solution is complete and we cut the starter branch.

---

## How it works

Users buy credit top-ups via Stripe Checkout. Each listing generation calls Bedrock (Claude Sonnet 4.6) and reports token usage to Stripe via Meter Events. Stripe's Pricing Plan draws down the credit balance automatically. When the balance drops below a threshold, an off-session PaymentIntent reloads it silently.

Stripe is the single source of truth for billing — no balance tracking in DynamoDB.

---

## Workshop modules

The workshop runs for 90 minutes and is split into two modules, led by the AWS SA and Stripe SA respectively. Participants build the whole app from scratch using Claude Code on a pre-provisioned EC2 instance (browser-based VS Code, no local setup).

**AWS Module** (~35 min) — Lambda + Bedrock + Cognito
- Scaffold the project with SAM and deploy the Lambda
- Call `bedrock.invoke_model()` to generate a real listing
- Add Cognito Hosted UI login and JWT verification

**Stripe Module** (~20 min) — billing, credits, usage-based pricing
- Set up the "Billing for LLM tokens" Pricing Plan in the Dashboard
- Implement Checkout to sell credit top-ups (with saved payment methods)
- Report token usage via Meter Events after each generation
- Enable auto-reload with off-session PaymentIntents

---

## Setup

### Prerequisites
- AWS account with Bedrock access (Claude Sonnet 4.6)
- Stripe account (test mode)
- Node 18+ · Python 3.11+ · AWS SAM CLI

### Stripe

Create a **"Billing for LLM tokens"** Pricing Plan in the Stripe Dashboard:

> Dashboard → Billing → Pricing Plans → Create pricing plan → select Claude Sonnet 4.6 → set markup → Save and activate

Copy `.env.example` → `.env`, add your secret key, then run:

```bash
cd backend
pip install -r requirements.txt
python setup_stripe.py
```

Register your Lambda Function URL as a webhook endpoint:

> Dashboard → Developers → Webhooks → Add endpoint
> Events: `checkout.session.completed`, `payment_intent.payment_failed`

Paste the signing secret into `.env` as `STRIPE_WEBHOOK_SECRET`.

### Deploy Lambda

```bash
cd backend
sam build && sam deploy --guided
```

### Frontend

```bash
npm install
npm run dev
```

---

## Running tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest tests/ -v
```

Tests use `moto` (AWS service mocks) for DynamoDB and the real Stripe test API. Requires `STRIPE_SECRET_KEY` in `.env`.
