```python
"""Zero-dependency payment-processor fee benchmark utilities (Dec 2026)."""
from .fees import (
    FEE_SNAPSHOT,
    LS_SHUTDOWN_DATE,
    STRIPE_MANAGED_37,
    compare_fees,
    ls_days_remaining,
    recommend_rail,
)

__all__ = [
    "FEE_SNAPSHOT",
    "LS_SHUTDOWN_DATE",
    "STRIPE_MANAGED_37",
    "compare_fees",
    "ls_days_remaining",
    "recommend_rail",
]
__version__ = "0.1.0"
