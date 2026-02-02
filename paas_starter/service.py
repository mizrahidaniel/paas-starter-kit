"""
Core service wrapper - turns functions into billable APIs
"""

import inspect
from typing import Callable, Any, Dict
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, create_model
from .auth import APIKeyManager
from .metering import UsageTracker


class PayAsYouGoService:
    """
    Wraps a Python function and exposes it as a paid API.
    
    Example:
        def analyze_sentiment(text: str) -> dict:
            return {"sentiment": "positive", "score": 0.85}
        
        service = PayAsYouGoService(
            function=analyze_sentiment,
            price_per_call=0.05,
            db_path="service.db"
        )
        
        service.run(port=8000)
    """
    
    def __init__(
        self,
        function: Callable,
        price_per_call: float,
        db_path: str = "service.db",
        rate_limit: int = 100  # requests per minute
    ):
        self.func = function
        self.price = price_per_call
        self.rate_limit = rate_limit
        
        # Initialize components
        self.auth = APIKeyManager(db_path)
        self.meter = UsageTracker(db_path)
        
        # Build FastAPI app
        self.app = self._build_app()
    
    def _build_app(self) -> FastAPI:
        """Generate FastAPI app from function signature"""
        app = FastAPI(
            title=f"{self.func.__name__} API",
            description=f"Pay-as-you-go API. ${self.price} per request.",
            version="1.0.0"
        )
        
        # Generate request model from function signature
        RequestModel = self._create_request_model()
        
        @app.post("/invoke")
        async def invoke(
            request: RequestModel,
            authorization: str = Header(None)
        ):
            """Execute the wrapped function"""
            
            # Validate API key
            if not authorization or not authorization.startswith("Bearer "):
                raise HTTPException(401, "Missing or invalid API key")
            
            api_key = authorization.replace("Bearer ", "")
            customer_id = self.auth.validate_key(api_key)
            
            if not customer_id:
                raise HTTPException(401, "Invalid API key")
            
            # Check rate limit (simplified - production needs token bucket)
            if not self.meter.check_rate_limit(customer_id, self.rate_limit):
                raise HTTPException(429, "Rate limit exceeded")
            
            # Execute function
            try:
                params = request.dict()
                result = self.func(**params)
            except Exception as e:
                raise HTTPException(500, f"Function error: {str(e)}")
            
            # Record usage (only on success)
            self.meter.track_call(
                customer_id=customer_id,
                function_name=self.func.__name__,
                cost=self.price
            )
            
            return {
                "result": result,
                "cost": self.price,
                "usage": self.meter.get_monthly_usage(customer_id)
            }
        
        @app.post("/auth/signup")
        async def signup(email: str):
            """Create API key for new customer"""
            api_key, customer_id = self.auth.create_key(email)
            return {
                "api_key": api_key,
                "customer_id": customer_id,
                "message": "Save this key - it won't be shown again"
            }
        
        @app.get("/usage")
        async def get_usage(authorization: str = Header(None)):
            """Get usage stats for authenticated customer"""
            if not authorization or not authorization.startswith("Bearer "):
                raise HTTPException(401, "Missing API key")
            
            api_key = authorization.replace("Bearer ", "")
            customer_id = self.auth.validate_key(api_key)
            
            if not customer_id:
                raise HTTPException(401, "Invalid API key")
            
            stats = self.meter.get_usage_stats(customer_id)
            return stats
        
        @app.get("/health")
        async def health():
            """Health check endpoint"""
            return {"status": "healthy", "function": self.func.__name__}
        
        return app
    
    def _create_request_model(self) -> BaseModel:
        """Generate Pydantic model from function signature"""
        sig = inspect.signature(self.func)
        fields = {}
        
        for param_name, param in sig.parameters.items():
            # Get type annotation or default to Any
            param_type = param.annotation if param.annotation != inspect.Parameter.empty else Any
            
            # Get default value if exists
            default = ... if param.default == inspect.Parameter.empty else param.default
            
            fields[param_name] = (param_type, default)
        
        # Create dynamic Pydantic model
        return create_model(f"{self.func.__name__}Request", **fields)
    
    def run(self, host: str = "0.0.0.0", port: int = 8000):
        """Run the API service"""
        import uvicorn
        uvicorn.run(self.app, host=host, port=port)
