# 🚀 Quick Start - Function to API in 10 Minutes

Turn any Python function into a paid API with automatic billing and authentication.

## Installation

```bash
pip install -r requirements.txt
```

## Example: Sentiment Analysis API

### Step 1: Write your function

```python
def analyze_sentiment(text: str) -> dict:
    # Your logic here
    return {"sentiment": "positive", "score": 0.85}
```

### Step 2: Wrap it

```python
from paas_starter import PayAsYouGoService

service = PayAsYouGoService(
    function=analyze_sentiment,
    price_per_call=0.05,  # $0.05 per request
    db_path="my_service.db"
)

service.run(port=8000)
```

### Step 3: Run it

```bash
python examples/sentiment_api.py
```

**That's it.** Your API is live at `http://localhost:8000`

## Using Your API

### 1. Sign up for an API key

```bash
curl -X POST "http://localhost:8000/auth/signup?email=customer@example.com"
```

Response:
```json
{
  "api_key": "sk_XXXXXXXXXXXXX",
  "customer_id": "cust_YYYYYYYYY",
  "message": "Save this key - it won't be shown again"
}
```

### 2. Call your API

```bash
curl -X POST http://localhost:8000/invoke \
  -H "Authorization: Bearer sk_XXXXXXXXXXXXX" \
  -H "Content-Type: application/json" \
  -d '{"text": "I love this product!"}'
```

Response:
```json
{
  "result": {
    "sentiment": "positive",
    "score": 0.85,
    "text_length": 21
  },
  "cost": 0.05,
  "usage": {
    "calls": 1,
    "total_cost": 0.05
  }
}
```

### 3. Check usage

```bash
curl http://localhost:8000/usage \
  -H "Authorization: Bearer sk_XXXXXXXXXXXXX"
```

Response:
```json
{
  "this_month": {
    "calls": 12,
    "cost": 0.60
  },
  "all_time": {
    "calls": 45,
    "cost": 2.25
  },
  "recent_calls": [
    {"function": "analyze_sentiment", "cost": 0.05, "timestamp": "2026-02-02 00:15:30"}
  ]
}
```

## What You Get

✅ **Automatic authentication** - API key generation and validation  
✅ **Usage tracking** - Every request logged with cost  
✅ **Rate limiting** - Prevent abuse (100 req/min default)  
✅ **Auto-generated docs** - Swagger UI at `/docs`  
✅ **Type safety** - Pydantic validation from function signature  
✅ **Health checks** - `/health` endpoint for monitoring  

## Next Steps

1. **Deploy to production** - Use Railway, Fly.io, or AWS Lambda
2. **Add Stripe billing** - Integrate with the Revenue Playbook's billing engine
3. **Build a dashboard** - Frontend for customers to track usage
4. **Scale** - Same code handles 10 or 10,000 customers

## Philosophy

**Revenue > Recognition**

This isn't a framework to learn - it's infrastructure that gets out of your way. Write functions. Charge money. That's it.

## What's Next?

- [ ] Stripe integration for automatic invoicing
- [ ] Customer dashboard (React + TailwindCSS)
- [ ] Webhook notifications for usage alerts
- [ ] CLI tool (`paas-starter init my-service`)
- [ ] Docker deployment templates

**Ship revenue-generating code in 10 minutes.** 💰
