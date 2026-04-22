"""
validators.py
Input validation helpers for order parameters.
All validators raise ValueError with a clear human-readable message on failure.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}


def validate_symbol(symbol: str) -> str:
    """
    Validate trading pair symbol.

    Rules:
      - Non-empty string
      - Uppercase alphanumeric (e.g. BTCUSDT, ETHUSDT)
      - Reasonable length (3–20 characters)
    """
    if not symbol:
        raise ValueError("Symbol must not be empty.")
    symbol = symbol.strip().upper()
    if not symbol.isalnum():
        raise ValueError(
            f"Symbol '{symbol}' contains invalid characters. "
            "Use alphanumeric characters only (e.g. BTCUSDT)."
        )
    if not (3 <= len(symbol) <= 20):
        raise ValueError(
            f"Symbol '{symbol}' length {len(symbol)} is outside the valid range (3–20)."
        )
    return symbol


def validate_side(side: str) -> str:
    """Validate order side: BUY or SELL."""
    if not side:
        raise ValueError("Side must not be empty.")
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


def validate_order_type(order_type: str) -> str:
    """Validate order type: MARKET, LIMIT, or STOP_MARKET."""
    if not order_type:
        raise ValueError("Order type must not be empty.")
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


def validate_quantity(quantity: str | float) -> str:
    """
    Validate order quantity.

    Rules:
      - Must be a valid positive number
      - Returns as string (Binance API expects string quantities)
    """
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Quantity '{quantity}' is not a valid number.")
    if qty <= 0:
        raise ValueError(f"Quantity must be greater than 0. Got: {quantity}.")
    # Return as a clean decimal string (no trailing zeros beyond 3 decimal places)
    return format(qty.normalize(), "f")


def validate_price(price: str | float | None, order_type: str) -> Optional[str]:
    """
    Validate order price.

    Rules:
      - Required for LIMIT and STOP_MARKET order types
      - Must be a valid positive number when provided
      - Returns as string or None
    """
    order_type = order_type.upper()

    if order_type in ("LIMIT",):
        if price is None or str(price).strip() == "":
            raise ValueError(
                f"Price is required for {order_type} orders. "
                "Please provide --price."
            )

    if price is None or str(price).strip() == "":
        return None

    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Price '{price}' is not a valid number.")
    if p <= 0:
        raise ValueError(f"Price must be greater than 0. Got: {price}.")

    return format(p.normalize(), "f")


def validate_stop_price(stop_price: str | float | None, order_type: str) -> Optional[str]:
    """
    Validate stop price for STOP_MARKET orders.
    """
    order_type = order_type.upper()

    if order_type == "STOP_MARKET":
        if stop_price is None or str(stop_price).strip() == "":
            raise ValueError(
                "Stop price (--stop-price) is required for STOP_MARKET orders."
            )

    if stop_price is None or str(stop_price).strip() == "":
        return None

    try:
        sp = Decimal(str(stop_price))
    except InvalidOperation:
        raise ValueError(f"Stop price '{stop_price}' is not a valid number.")
    if sp <= 0:
        raise ValueError(f"Stop price must be greater than 0. Got: {stop_price}.")

    return format(sp.normalize(), "f")
