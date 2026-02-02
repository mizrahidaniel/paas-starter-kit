"""
Stripe billing integration - collect payment for API usage
"""

import stripe
import sqlite3
from typing import Dict, Optional
from datetime import datetime, timedelta


class BillingManager:
    """
    Manage Stripe billing for API usage.
    
    Features:
    - Automatic monthly invoicing
    - Usage-based billing (metered)
    - Payment method management
    - Invoice history
    """
    
    def __init__(self, db_path: str, stripe_secret_key: str):
        self.db_path = db_path
        stripe.api_key = stripe_secret_key
        self._init_db()
    
    def _init_db(self):
        """Create billing tables"""
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,
                email TEXT NOT NULL,
                stripe_customer_id TEXT UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT NOT NULL,
                stripe_invoice_id TEXT UNIQUE,
                amount REAL NOT NULL,
                status TEXT NOT NULL,
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS payment_methods (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT NOT NULL,
                stripe_payment_method_id TEXT UNIQUE,
                card_last4 TEXT,
                card_brand TEXT,
                is_default BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
            )
        """)
        conn.commit()
        conn.close()
    
    def create_customer(self, customer_id: str, email: str) -> str:
        """
        Create Stripe customer and link to local customer_id.
        Returns stripe_customer_id.
        """
        # Create in Stripe
        stripe_customer = stripe.Customer.create(
            email=email,
            metadata={"local_customer_id": customer_id}
        )
        
        # Store mapping
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            """INSERT OR REPLACE INTO customers (customer_id, email, stripe_customer_id)
               VALUES (?, ?, ?)""",
            (customer_id, email, stripe_customer.id)
        )
        conn.commit()
        conn.close()
        
        return stripe_customer.id
    
    def get_stripe_customer_id(self, customer_id: str) -> Optional[str]:
        """Get Stripe customer ID for local customer"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            "SELECT stripe_customer_id FROM customers WHERE customer_id = ?",
            (customer_id,)
        )
        row = cursor.fetchone()
        conn.close()
        return row[0] if row else None
    
    def add_payment_method(
        self,
        customer_id: str,
        payment_method_id: str,
        set_default: bool = True
    ) -> Dict:
        """
        Attach payment method to customer.
        payment_method_id comes from Stripe.js on frontend.
        """
        stripe_customer_id = self.get_stripe_customer_id(customer_id)
        if not stripe_customer_id:
            raise ValueError("Customer not found in Stripe")
        
        # Attach to Stripe customer
        payment_method = stripe.PaymentMethod.attach(
            payment_method_id,
            customer=stripe_customer_id
        )
        
        # Set as default if requested
        if set_default:
            stripe.Customer.modify(
                stripe_customer_id,
                invoice_settings={"default_payment_method": payment_method_id}
            )
        
        # Store locally
        conn = sqlite3.connect(self.db_path)
        
        # Clear other defaults if this is default
        if set_default:
            conn.execute(
                "UPDATE payment_methods SET is_default = 0 WHERE customer_id = ?",
                (customer_id,)
            )
        
        conn.execute(
            """INSERT INTO payment_methods 
               (customer_id, stripe_payment_method_id, card_last4, card_brand, is_default)
               VALUES (?, ?, ?, ?, ?)""",
            (
                customer_id,
                payment_method_id,
                payment_method.card.last4,
                payment_method.card.brand,
                1 if set_default else 0
            )
        )
        conn.commit()
        conn.close()
        
        return {
            "payment_method_id": payment_method_id,
            "card_last4": payment_method.card.last4,
            "card_brand": payment_method.card.brand
        }
    
    def create_invoice(
        self,
        customer_id: str,
        usage_amount: float,
        period_start: str,
        period_end: str,
        auto_advance: bool = True
    ) -> Dict:
        """
        Create Stripe invoice for usage period.
        
        Args:
            customer_id: Local customer ID
            usage_amount: Total charges for period
            period_start: Start date (YYYY-MM-DD)
            period_end: End date (YYYY-MM-DD)
            auto_advance: Auto-finalize and charge (default True)
        
        Returns:
            Invoice details with Stripe invoice ID
        """
        stripe_customer_id = self.get_stripe_customer_id(customer_id)
        if not stripe_customer_id:
            raise ValueError("Customer not found in Stripe")
        
        # Create invoice item
        stripe.InvoiceItem.create(
            customer=stripe_customer_id,
            amount=int(usage_amount * 100),  # Convert to cents
            currency="usd",
            description=f"API usage: {period_start} to {period_end}"
        )
        
        # Create and finalize invoice
        invoice = stripe.Invoice.create(
            customer=stripe_customer_id,
            auto_advance=auto_advance,  # Finalize automatically
            collection_method="charge_automatically"
        )
        
        if auto_advance:
            invoice = stripe.Invoice.finalize_invoice(invoice.id)
        
        # Store locally
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            """INSERT INTO invoices 
               (customer_id, stripe_invoice_id, amount, status, period_start, period_end)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (customer_id, invoice.id, usage_amount, invoice.status, period_start, period_end)
        )
        conn.commit()
        conn.close()
        
        return {
            "invoice_id": invoice.id,
            "amount": usage_amount,
            "status": invoice.status,
            "hosted_invoice_url": invoice.hosted_invoice_url
        }
    
    def get_customer_invoices(self, customer_id: str) -> list:
        """Get all invoices for customer"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            """SELECT stripe_invoice_id, amount, status, period_start, period_end, created_at
               FROM invoices
               WHERE customer_id = ?
               ORDER BY created_at DESC""",
            (customer_id,)
        )
        
        invoices = [
            {
                "invoice_id": row[0],
                "amount": row[1],
                "status": row[2],
                "period_start": row[3],
                "period_end": row[4],
                "created_at": row[5]
            }
            for row in cursor.fetchall()
        ]
        conn.close()
        return invoices
    
    def update_invoice_status(self, stripe_invoice_id: str, status: str):
        """Update invoice status from webhook"""
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            "UPDATE invoices SET status = ? WHERE stripe_invoice_id = ?",
            (status, stripe_invoice_id)
        )
        conn.commit()
        conn.close()
    
    def generate_monthly_invoices(self, usage_tracker) -> Dict[str, Dict]:
        """
        Generate invoices for all customers based on last month's usage.
        
        Args:
            usage_tracker: UsageTracker instance to query usage
        
        Returns:
            Dict mapping customer_id -> invoice details
        """
        # Get last month's date range
        today = datetime.now()
        last_month_end = today.replace(day=1) - timedelta(days=1)
        last_month_start = last_month_end.replace(day=1)
        
        period_start = last_month_start.strftime("%Y-%m-%d")
        period_end = last_month_end.strftime("%Y-%m-%d")
        
        # Get all customers with usage
        conn = sqlite3.connect(self.db_path)
        cursor = conn.execute(
            """SELECT DISTINCT customer_id
               FROM usage_events
               WHERE timestamp >= ? AND timestamp < ?""",
            (period_start, period_end + " 23:59:59")
        )
        customer_ids = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        invoices = {}
        for customer_id in customer_ids:
            # Get usage amount
            stats = usage_tracker.get_usage_stats(customer_id)
            amount = stats["this_month"]["cost"]
            
            if amount > 0:
                try:
                    invoice = self.create_invoice(
                        customer_id=customer_id,
                        usage_amount=amount,
                        period_start=period_start,
                        period_end=period_end
                    )
                    invoices[customer_id] = invoice
                except Exception as e:
                    invoices[customer_id] = {"error": str(e)}
        
        return invoices
