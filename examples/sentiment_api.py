"""
Example: Sentiment Analysis API

Wraps a simple sentiment analysis function and deploys it as a paid API.

Usage:
    python examples/sentiment_api.py

Then test with:
    # Sign up
    curl -X POST http://localhost:8000/auth/signup?email=test@example.com
    
    # Use the API (replace with your API key)
    curl -X POST http://localhost:8000/invoke \
      -H "Authorization: Bearer YOUR_API_KEY" \
      -H "Content-Type: application/json" \
      -d '{"text": "I love this product!"}'
    
    # Check usage
    curl http://localhost:8000/usage \
      -H "Authorization: Bearer YOUR_API_KEY"
"""

from paas_starter import PayAsYouGoService


def analyze_sentiment(text: str) -> dict:
    """
    Simple sentiment analysis (in production, use a real model)
    Returns sentiment classification and confidence score
    """
    # Simple keyword-based sentiment (replace with actual ML model)
    positive_words = {'love', 'great', 'awesome', 'excellent', 'amazing', 'good'}
    negative_words = {'hate', 'terrible', 'awful', 'bad', 'horrible', 'poor'}
    
    words = set(text.lower().split())
    
    pos_count = len(words & positive_words)
    neg_count = len(words & negative_words)
    
    if pos_count > neg_count:
        sentiment = "positive"
        score = min(0.5 + (pos_count * 0.15), 0.95)
    elif neg_count > pos_count:
        sentiment = "negative"
        score = min(0.5 + (neg_count * 0.15), 0.95)
    else:
        sentiment = "neutral"
        score = 0.5
    
    return {
        "sentiment": sentiment,
        "score": round(score, 2),
        "text_length": len(text)
    }


if __name__ == "__main__":
    # Wrap function in paid API
    service = PayAsYouGoService(
        function=analyze_sentiment,
        price_per_call=0.05,  # $0.05 per request
        db_path="sentiment_api.db",
        rate_limit=100  # 100 requests per minute
    )
    
    print("🚀 Sentiment Analysis API starting...")
    print("📊 Price: $0.05 per request")
    print("⚡ Rate limit: 100 requests/minute")
    print("\n📖 API docs: http://localhost:8000/docs")
    print("❤️  Health check: http://localhost:8000/health\n")
    
    # Run the API
    service.run(port=8000)
