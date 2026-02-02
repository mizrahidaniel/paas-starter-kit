"""
Simple API key authentication
"""

import secrets
import hashlib
import sqlite3
from typing import Optional, Tuple


class APIKeyManager:
    """Manage API keys and customer authentication"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Create auth tables if they don't exist"""
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,
                email TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS api_keys (
                key_hash TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
            )
        """)
        conn.commit()
        conn.close()
    
    def create_key(self, email: str) -> Tuple[str, str]:
        """
        Generate new API key for customer
        Returns: (api_key, customer_id)
        """
        # Generate random customer ID
        customer_id = f"cust_{secrets.token_urlsafe(16)}"
        
        # Generate API key
        api_key = f"sk_{secrets.token_urlsafe(32)}"
        key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        
        # Store in database
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT INTO customers (customer_id, email) VALUES (?, ?)",
                (customer_id, email)
            )
            conn.execute(
                "INSERT INTO api_keys (key_hash, customer_id) VALUES (?, ?)",
                (key_hash, customer_id)
            )
            conn.commit()
        finally:
            conn.close()
        
        return api_key, customer_id
    
    def validate_key(self, api_key: str) -> Optional[str]:
        """
        Validate API key and return customer_id if valid
        Returns None if invalid
        """
        key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            "SELECT customer_id FROM api_keys WHERE key_hash = ?",
            (key_hash,)
        )
        row = cursor.fetchone()
        conn.close()
        
        return row[0] if row else None
    
    def revoke_key(self, api_key: str) -> bool:
        """Revoke an API key"""
        key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            "DELETE FROM api_keys WHERE key_hash = ?",
            (key_hash,)
        )
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        
        return deleted
