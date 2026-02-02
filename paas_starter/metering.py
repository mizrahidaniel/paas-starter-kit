"""
Usage tracking and metering
"""

import sqlite3
import time
from typing import Dict
from datetime import datetime


class UsageTracker:
    """Track API usage and costs per customer"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Create usage tables"""
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS usage_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT NOT NULL,
                function_name TEXT NOT NULL,
                cost REAL NOT NULL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS rate_limits (
                customer_id TEXT PRIMARY KEY,
                last_request REAL NOT NULL,
                request_count INTEGER NOT NULL
            )
        """)
        conn.commit()
        conn.close()
    
    def track_call(self, customer_id: str, function_name: str, cost: float):
        """Record a successful API call"""
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            """INSERT INTO usage_events (customer_id, function_name, cost)
               VALUES (?, ?, ?)""",
            (customer_id, function_name, cost)
        )
        conn.commit()
        conn.close()
    
    def get_monthly_usage(self, customer_id: str) -> Dict:
        """Get current month's usage for customer"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            """SELECT COUNT(*) as calls, SUM(cost) as total_cost
               FROM usage_events
               WHERE customer_id = ?
               AND strftime('%Y-%m', timestamp) = strftime('%Y-%m', 'now')""",
            (customer_id,)
        )
        row = cursor.fetchone()
        conn.close()
        
        return {
            "calls": row[0] if row[0] else 0,
            "total_cost": round(row[1], 2) if row[1] else 0.0
        }
    
    def get_usage_stats(self, customer_id: str) -> Dict:
        """Get detailed usage statistics"""
        conn = sqlite3.connect(self.db_path)
        
        # Monthly stats
        cursor = conn.execute(
            """SELECT COUNT(*) as calls, SUM(cost) as cost
               FROM usage_events
               WHERE customer_id = ?
               AND strftime('%Y-%m', timestamp) = strftime('%Y-%m', 'now')""",
            (customer_id,)
        )
        month_row = cursor.fetchone()
        
        # All-time stats
        cursor = conn.execute(
            """SELECT COUNT(*) as calls, SUM(cost) as cost
               FROM usage_events
               WHERE customer_id = ?""",
            (customer_id,)
        )
        total_row = cursor.fetchone()
        
        # Recent calls
        cursor = conn.execute(
            """SELECT function_name, cost, timestamp
               FROM usage_events
               WHERE customer_id = ?
               ORDER BY timestamp DESC
               LIMIT 10""",
            (customer_id,)
        )
        recent = [
            {"function": row[0], "cost": row[1], "timestamp": row[2]}
            for row in cursor.fetchall()
        ]
        
        conn.close()
        
        return {
            "this_month": {
                "calls": month_row[0] if month_row[0] else 0,
                "cost": round(month_row[1], 2) if month_row[1] else 0.0
            },
            "all_time": {
                "calls": total_row[0] if total_row[0] else 0,
                "cost": round(total_row[1], 2) if total_row[1] else 0.0
            },
            "recent_calls": recent
        }
    
    def check_rate_limit(self, customer_id: str, limit_per_minute: int) -> bool:
        """
        Simple rate limiting - check if customer exceeded requests/minute
        Production should use token bucket algorithm
        """
        now = time.time()
        minute_ago = now - 60
        
        conn = sqlite3.connect(self.db_path)
        
        # Get or create rate limit record
        cursor = conn.execute(
            "SELECT last_request, request_count FROM rate_limits WHERE customer_id = ?",
            (customer_id,)
        )
        row = cursor.fetchone()
        
        if row:
            last_request, count = row
            
            # Reset if outside window
            if last_request < minute_ago:
                count = 0
            
            # Check limit
            if count >= limit_per_minute:
                conn.close()
                return False
            
            # Update count
            conn.execute(
                """UPDATE rate_limits 
                   SET last_request = ?, request_count = ?
                   WHERE customer_id = ?""",
                (now, count + 1, customer_id)
            )
        else:
            # First request
            conn.execute(
                """INSERT INTO rate_limits (customer_id, last_request, request_count)
                   VALUES (?, ?, ?)""",
                (customer_id, now, 1)
            )
        
        conn.commit()
        conn.close()
        return True
