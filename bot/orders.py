"""
orders.py
High-level order placement logic.

This layer sits between the CLI and the raw API client.  It:
  - Accepts already-validated parameters
  - Delegates to BinanceFuturesClient
  - Formats and returns a clean OrderResult for display
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from .client import BinanceFuturesClient
from .logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class OrderResult:
    """Structured representation of a completed order response."""

    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    orig_qty: Optional[str] = None
    executed_qty: Optional[str] = None
    avg_price: Optional[str] = None
    price: Optional[str] = None
    stop_price: Optional[str] = None
    status: Optional[str] = None
    time_in_force: Optional[str] = None
    transact_time: Optional[int] = None
    error_message: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_response(cls, data: Dict[str, Any]) -> "OrderResult":
        """Build an OrderResult from the raw Binance API response dict."""
        return cls(
            success=True,
            order_id=data.get("orderId"),
            client_order_id=data.get("clientOrderId"),
            symbol=data.get("symbol"),
            side=data.get("side"),
            order_type=data.get("type"),
            orig_qty=data.get("origQty"),
            executed_qty=data.get("executedQty"),
            avg_price=data.get("avgPrice"),
            price=data.get("price"),
            stop_price=data.get("stopPrice"),
            status=data.get("status"),
            time_in_force=data.get("timeInForce"),
            transact_time=data.get("updateTime") or data.get("time"),
            raw=data,
        )

    @classmethod
    def from_error(cls, message: str) -> "OrderResult":
        """Build a failed OrderResult."""
        return cls(success=False, error_message=message)


# --------------------------------------------------------------------------- #
#  Order placement functions
# --------------------------------------------------------------------------- #


def place_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str,
    reduce_only: bool = False,
) -> OrderResult:
    """
    Place a MARKET order on Binance Futures USDT-M.

    Args:
        client:      Authenticated BinanceFuturesClient.
        symbol:      Trading pair (e.g. "BTCUSDT").
        side:        "BUY" or "SELL".
        quantity:    Order quantity as a string.
        reduce_only: If True, order will only reduce an existing position.

    Returns:
        OrderResult dataclass.
    """
    logger.info(
        "place_market_order | symbol=%s side=%s qty=%s reduce_only=%s",
        symbol, side, quantity, reduce_only,
    )
    try:
        raw = client.new_order(
            symbol=symbol,
            side=side,
            order_type="MARKET",
            quantity=quantity,
            reduce_only=reduce_only,
        )
        result = OrderResult.from_response(raw)
        logger.info("Market order succeeded | orderId=%s", result.order_id)
        return result
    except Exception as exc:
        logger.error("Market order failed | %s", exc)
        return OrderResult.from_error(str(exc))


def place_limit_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str,
    price: str,
    time_in_force: str = "GTC",
    reduce_only: bool = False,
) -> OrderResult:
    """
    Place a LIMIT order on Binance Futures USDT-M.

    Args:
        client:        Authenticated BinanceFuturesClient.
        symbol:        Trading pair (e.g. "BTCUSDT").
        side:          "BUY" or "SELL".
        quantity:      Order quantity as a string.
        price:         Limit price as a string.
        time_in_force: "GTC" (default), "IOC", or "FOK".
        reduce_only:   If True, order will only reduce an existing position.

    Returns:
        OrderResult dataclass.
    """
    logger.info(
        "place_limit_order | symbol=%s side=%s qty=%s price=%s tif=%s reduce_only=%s",
        symbol, side, quantity, price, time_in_force, reduce_only,
    )
    try:
        raw = client.new_order(
            symbol=symbol,
            side=side,
            order_type="LIMIT",
            quantity=quantity,
            price=price,
            time_in_force=time_in_force,
            reduce_only=reduce_only,
        )
        result = OrderResult.from_response(raw)
        logger.info("Limit order succeeded | orderId=%s status=%s", result.order_id, result.status)
        return result
    except Exception as exc:
        logger.error("Limit order failed | %s", exc)
        return OrderResult.from_error(str(exc))


def place_stop_market_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    quantity: str,
    stop_price: str,
    reduce_only: bool = False,
) -> OrderResult:
    """
    Place a STOP_MARKET order (bonus order type) on Binance Futures USDT-M.

    The order triggers a market order when the price crosses stop_price.

    Args:
        client:      Authenticated BinanceFuturesClient.
        symbol:      Trading pair (e.g. "BTCUSDT").
        side:        "BUY" or "SELL".
        quantity:    Order quantity as a string.
        stop_price:  Trigger price as a string.
        reduce_only: If True, order will only reduce an existing position.

    Returns:
        OrderResult dataclass.
    """
    logger.info(
        "place_stop_market_order | symbol=%s side=%s qty=%s stop_price=%s reduce_only=%s",
        symbol, side, quantity, stop_price, reduce_only,
    )
    try:
        raw = client.new_order(
            symbol=symbol,
            side=side,
            order_type="STOP_MARKET",
            quantity=quantity,
            stop_price=stop_price,
            reduce_only=reduce_only,
        )
        result = OrderResult.from_response(raw)
        logger.info(
            "Stop-Market order succeeded | orderId=%s status=%s",
            result.order_id, result.status,
        )
        return result
    except Exception as exc:
        logger.error("Stop-Market order failed | %s", exc)
        return OrderResult.from_error(str(exc))
