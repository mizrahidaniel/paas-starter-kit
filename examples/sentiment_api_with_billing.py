"""
Example: Sentiment API with Stripe billing

This shows how to wrap a sentiment analysis function with:
- API authentication
- Usage tracking
- Automatic Stripe billing

Prerequisites:
1. Stripe account (https://stripe.com)
2. Get your secret key from dashboard
3. Set environment variable: export STRIPE_SECRET_KEY="sk_test_..."

Running:
    python sentiment_api_with_billing.py

Testing:
    # 1. Create API key
    curl -X POST http://localhost:8000/auth/signup?email=customer@example.com
    
    # 2. Set up billing
    curl -X POST http://localhost:8000/billing/setup?email=customer@example.com \
         -H "Authorization: Bearer YOUR_API_KEY"
    
    # 3. Make API calls (usage tracked)
    curl -X POST http://localhost:8000/invoke \
         -H "Authorization: Bearer YOUR_API_KEY" \
         -H "Content-Type: application/json" \
         -d '{"text": "I love this product!"}'
    
    # 4. Check usage
    curl http://localhost:8000/usage \
         -H "Authorization: Bearer YOUR_API_KEY"
    
    # 5. View invoices
    curl http://localhost:8000/billing/invoices \
         -H "Authorization: Bearer YOUR_API_KEY"
"""

import os
from paas_starter import PayAsYouGoService


# Your ML/AI function
def analyze_sentiment(text: str) -> dict:
    """
    Analyze sentiment of text.
    In production, this would use a real ML model.
    """
    # Simplified demo logic
    positive_words = ["love", "great", "awesome", "excellent", "happy"]
    negative_words = ["hate", "terrible", "awful", "bad", "sad"]
    
    text_lower = text.lower()
    
    pos_count = sum(1 for word in positive_words if word in text_lower)
    neg_count = sum(1 for word in negative_words if word in text_lower)
    
    if pos_count > neg_count:
        sentiment = "positive"
        score = min(0.9, 0.5 + (pos_count * 0.1))
    elif neg_count > pos_count:
        sentiment = "negative"
        score = max(0.1, 0.5 - (neg_count * 0.1))
    else:
        sentiment = "neutral"
        score = 0.5
    
    return {
        "sentiment": sentiment,
        "score": round(score, 2),
        "text_length": len(text)
    }


if __name__ == "__main__":
    # Get Stripe key from environment
    stripe_key = os.getenv("STRIPE_SECRET_KEY")
    
    if not stripe_key:
        print("⚠️  Warning: STRIPE_SECRET_KEY not set - billing disabled")
        print("Set it with: export STRIPE_SECRET_KEY='sk_test_...'")
        print()
    
    # Wrap function as paid API
    service = PayAsYouGoService(
        function=analyze_sentiment,
        price_per_call=0.05,  # $0.05 per request
        db_path="sentiment_api.db",
        rate_limit=100,  # 100 requests/minute per customer
        stripe_secret_key=stripe_key
    )
    
    print("🚀 Sentiment API running!")
    print("📖 Docs: http://localhost:8000/docs")
    print("💰 Revenue: $0.05 per request")
    print()
    
    if stripe_key:
        print("✅ Billing enabled (Stripe)")
    else:
        print("❌ Billing disabled (set STRIPE_SECRET_KEY)")
    
    print()
    
    # Run the service
    service.run(host="0.0.0.0", port=8000)
