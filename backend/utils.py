import numpy as np
import pandas as pd
from typing import Any

GLOBAL_CURRENCY_SYMBOL = "₹"

def get_currency_symbol() -> str:
    return GLOBAL_CURRENCY_SYMBOL

def set_currency_symbol(sym: str):
    global GLOBAL_CURRENCY_SYMBOL
    GLOBAL_CURRENCY_SYMBOL = sym

def format_currency(value: float, force_format: bool = False) -> str:
    """
    Format value as currency using global symbol
    Supports Crore/Lakh formatting for ₹, and M/K for $.
    """
    val = float(value)
    abs_val = abs(val)
    sign = "-" if val < 0 else ""
    
    if GLOBAL_CURRENCY_SYMBOL == "₹":
        if abs_val >= 1_000_000_0:
            return f"{sign}₹{abs_val/10000000:,.2f} Cr"
        elif abs_val >= 1_000_00:
            return f"{sign}₹{abs_val/100000:,.2f} Lakh"
        else:
            return f"{sign}₹{abs_val:,.0f}"
    else:
        # Default to standard International formatting ($ M/K)
        if abs_val >= 1_000_000:
            return f"{sign}{GLOBAL_CURRENCY_SYMBOL}{abs_val/1_000_000:,.2f}M"
        elif abs_val >= 1_000:
            return f"{sign}{GLOBAL_CURRENCY_SYMBOL}{abs_val/1_000:,.1f}K"
        else:
            return f"{sign}{GLOBAL_CURRENCY_SYMBOL}{abs_val:,.2f}"

def format_currency_inline(value: float) -> str:
    """Format strictly like: $X,XXX or ₹X,XXX"""
    return f"{GLOBAL_CURRENCY_SYMBOL}{float(value):,.0f}"

def sanitize_for_json(obj: Any) -> Any:
    """
    Recursively convert NumPy types and other non-serializable objects
    into standard Python primitives.
    """
    if isinstance(obj, dict):
        return {k: sanitize_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple, set)):
        return [sanitize_for_json(v) for v in obj]
    elif isinstance(obj, (np.int64, np.int32, np.int16, np.int8)):
        return int(obj)
    elif isinstance(obj, (np.float64, np.float32, np.float16)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return [sanitize_for_json(v) for v in obj.tolist()]
    elif isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    elif pd.isna(obj):
        return None
    else:
        return obj
