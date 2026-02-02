"""
PayAsYouGo Starter Kit
Turn any Python function into a billable API in minutes.
"""

from .service import PayAsYouGoService
from .auth import APIKeyManager
from .metering import UsageTracker

__version__ = "0.1.0"
__all__ = ["PayAsYouGoService", "APIKeyManager", "UsageTracker"]
