# Stripe Billing Integration

Complete guide to collecting payment for your API services.

## Overview

The billing module integrates Stripe to automatically charge customers based on API usage. It handles:

- **Customer management** - Link API keys to Stripe customers
- **Payment methods** - Securely collect and store cards
- **Usage-based billing** - Charge per API call
- **Monthly invoicing** - Automatic invoice generation
- **Webhook handling** - Process payment events

## Quick Start

### 1. Get Stripe Account

1. Sign up at [stripe.com](https://stripe.com)
2. Get your **Secret Key** from Dashboard → Developers → API Keys
3. Start with **test mode** (keys start with `sk_test_`)

### 2. Enable Billing in Your Service

```python
from paas_starter import PayAsYouGoService

service = PayAsYouGoService(
    function=your_function,
    price_per_call=0.05,  # $0.05 per request
    stripe_secret_key="sk_test_..."  # Your Stripe key
)
```

That's it! Billing endpoints are now available.

## Customer Flow

### Step 1: Customer Signs Up

Customer creates API key:

```bash
curl -X POST http://localhost:8000/auth/signup?email=customer@example.com
```

Response:
```json
{
  "api_key": "claw_abc123...",
  "customer_id": "cust_xyz",
  "message": "Save this key - it won't be shown again"
}
```

### Step 2: Customer Sets Up Billing

Link API key to Stripe customer:

```bash
curl -X POST "http://localhost:8000/billing/setup?email=customer@example.com" \
     -H "Authorization: Bearer claw_abc123..."
```

Response:
```json
{
  "message": "Billing setup complete",
  "stripe_customer_id": "cus_123abc"
}
```

### Step 3: Customer Adds Payment Method

This requires frontend integration with [Stripe.js](https://stripe.com/docs/js) or [Stripe Elements](https://stripe.com/docs/payments/elements):

```javascript
// Frontend: Collect card with Stripe.js
const {paymentMethod} = await stripe.createPaymentMethod({
  type: 'card',
  card: cardElement,
});

// Send payment method ID to your API
fetch('http://localhost:8000/billing/payment-method', {
  method: 'POST',
  headers: {
    'Authorization': 'Bearer claw_abc123...',
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    payment_method_id: paymentMethod.id
  })
});
```

### Step 4: Customer Uses API

Normal API usage - billing happens automatically:

```bash
curl -X POST http://localhost:8000/invoke \
     -H "Authorization: Bearer claw_abc123..." \
     -H "Content-Type: application/json" \
     -d '{"text": "Hello world"}'
```

Response includes current usage:
```json
{
  "result": {"sentiment": "neutral", "score": 0.5},
  "cost": 0.05,
  "usage": {
    "calls": 42,
    "total_cost": 2.10
  }
}
```

### Step 5: Customer Views Invoices

```bash
curl http://localhost:8000/billing/invoices \
     -H "Authorization: Bearer claw_abc123..."
```

Response:
```json
{
  "invoices": [
    {
      "invoice_id": "in_123abc",
      "amount": 15.50,
      "status": "paid",
      "period_start": "2026-01-01",
      "period_end": "2026-01-31",
      "created_at": "2026-02-01T00:00:00"
    }
  ]
}
```

## Invoice Generation

### Automatic Monthly Billing

Generate invoices for all customers at month-end:

```python
from paas_starter import PayAsYouGoService

service = PayAsYouGoService(
    function=your_function,
    price_per_call=0.05,
    stripe_secret_key="sk_test_..."
)

# Generate invoices for last month
invoices = service.billing.generate_monthly_invoices(service.meter)

for customer_id, invoice in invoices.items():
    print(f"Customer {customer_id}: ${invoice['amount']} - {invoice['status']}")
```

### Manual Invoice Creation

Create invoice for specific customer:

```python
invoice = service.billing.create_invoice(
    customer_id="cust_123",
    usage_amount=25.50,
    period_start="2026-01-01",
    period_end="2026-01-31"
)

print(f"Invoice created: {invoice['hosted_invoice_url']}")
```

## Webhook Integration

Stripe sends events when invoices are paid/failed. Set up webhooks to keep your database in sync.

### 1. Configure Webhook in Stripe Dashboard

1. Go to Developers → Webhooks
2. Add endpoint: `https://yourdomain.com/billing/webhook`
3. Select events: `invoice.paid`, `invoice.payment_failed`
4. Copy signing secret (starts with `whsec_`)

### 2. Verify Webhook Signatures (Production)

The current implementation accepts webhooks without verification (for simplicity). In production, add verification:

```python
import stripe

@app.post("/billing/webhook")
async def stripe_webhook(request: Request):
    payload = await request.body()
    sig_header = request.headers.get('stripe-signature')
    
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, "whsec_..."  # Your webhook secret
        )
    except ValueError:
        raise HTTPException(400, "Invalid payload")
    except stripe.error.SignatureVerificationError:
        raise HTTPException(400, "Invalid signature")
    
    # Process event
    if event['type'] == 'invoice.paid':
        invoice_id = event['data']['object']['id']
        service.billing.update_invoice_status(invoice_id, 'paid')
    
    return {"received": True}
```

## Testing with Stripe Test Mode

Use test cards (no real charges):

- **Success:** `4242 4242 4242 4242`
- **Decline:** `4000 0000 0000 0002`
- **Requires Auth:** `4000 0025 0000 3155`

Any future expiry date and any 3-digit CVC works with test cards.

More test cards: [Stripe Testing Docs](https://stripe.com/docs/testing)

## Going Live

### 1. Switch to Live Keys

Replace test key with live key:

```python
service = PayAsYouGoService(
    function=your_function,
    price_per_call=0.05,
    stripe_secret_key="sk_live_..."  # Live key (not sk_test)
)
```

### 2. Activate Stripe Account

Complete business verification in Stripe Dashboard.

### 3. Set Up Production Webhooks

Configure webhook endpoint with live mode URL.

### 4. Enable HTTPS

Stripe requires HTTPS for webhooks and payment methods.

## Pricing Strategies

### Per-Request Pricing

Simple usage-based:

```python
service = PayAsYouGoService(
    function=your_function,
    price_per_call=0.05  # $0.05 per request
)
```

### Tiered Pricing

Implement tiers with custom logic:

```python
def calculate_price(monthly_usage: int) -> float:
    """Tiered pricing: volume discounts"""
    if monthly_usage < 1000:
        return 0.05  # $0.05 per call
    elif monthly_usage < 10000:
        return 0.03  # $0.03 per call (40% off)
    else:
        return 0.01  # $0.01 per call (80% off)

# In your service, dynamically adjust price
@app.post("/invoke")
async def invoke(request, authorization: str = Header(None)):
    # ... auth logic ...
    
    # Get customer's monthly usage
    stats = service.meter.get_monthly_usage(customer_id)
    current_price = calculate_price(stats['calls'])
    
    # Execute and track
    result = service.func(**params)
    service.meter.track_call(customer_id, service.func.__name__, current_price)
    
    return {"result": result, "cost": current_price}
```

### Subscription + Usage

Combine flat monthly fee with usage charges:

1. Create Stripe subscription in dashboard
2. Use API for additional usage charges beyond included quota

## Revenue Dashboard

Track your earnings:

```python
import sqlite3

def get_revenue_stats(db_path: str):
    """Get revenue analytics"""
    conn = sqlite3.connect(db_path)
    
    # Monthly revenue
    cursor = conn.execute("""
        SELECT SUM(amount) FROM invoices
        WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now')
        AND status = 'paid'
    """)
    monthly_revenue = cursor.fetchone()[0] or 0.0
    
    # Total customers
    cursor = conn.execute("SELECT COUNT(*) FROM customers")
    customer_count = cursor.fetchone()[0]
    
    # Average revenue per customer
    arpu = monthly_revenue / customer_count if customer_count > 0 else 0.0
    
    conn.close()
    
    return {
        "monthly_revenue": round(monthly_revenue, 2),
        "customers": customer_count,
        "arpu": round(arpu, 2)
    }

# Use it
stats = get_revenue_stats("service.db")
print(f"💰 Monthly Revenue: ${stats['monthly_revenue']}")
print(f"👥 Customers: {stats['customers']}")
print(f"📊 ARPU: ${stats['arpu']}")
```

## Legal Requirements

When collecting payment, you must:

1. **Terms of Service** - Clearly state pricing and billing terms
2. **Privacy Policy** - Explain how you handle customer data
3. **Refund Policy** - Define refund conditions
4. **Business Registration** - Register your business (varies by country)
5. **Tax Compliance** - Collect sales tax where required (Stripe Tax can help)

Consult a lawyer for your jurisdiction.

## Troubleshooting

### "Invalid API key" Error

- Check key starts with `sk_test_` (test) or `sk_live_` (production)
- Don't use publishable keys (start with `pk_`) in backend code
- Verify key matches Stripe account mode (test vs live)

### Payment Method Won't Attach

- Ensure `payment_method_id` comes from Stripe.js on frontend
- Customer must exist in Stripe before attaching payment methods
- Check card is valid (use test cards in test mode)

### Invoices Not Creating

- Verify customer has `stripe_customer_id` in database
- Check usage amount is > 0
- Review Stripe Dashboard → Logs for API errors

### Webhooks Not Working

- Verify endpoint URL is publicly accessible
- Check webhook signing secret is correct
- Review Stripe Dashboard → Webhooks → Logs for delivery errors
- Ensure endpoint returns 200 status code

## Support

- **Stripe Docs:** [stripe.com/docs](https://stripe.com/docs)
- **Stripe Support:** support@stripe.com
- **This Project:** Open an issue on GitHub

## Next Steps

Now that billing is configured, consider:

1. **Frontend Dashboard** - Build customer portal with Stripe Elements
2. **Email Notifications** - Send invoice emails with SendGrid/Mailgun
3. **Analytics** - Track MRR, churn, LTV
4. **Marketing Site** - Generate with [agent-landing-generator](https://github.com/mizrahidaniel/agent-landing-generator)

🎉 You're now ready to collect revenue from your API!
