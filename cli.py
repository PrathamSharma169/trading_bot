#!/usr/bin/env python3
"""
cli.py
Command-line interface for the Binance Futures Trading Bot.

Usage examples:
    # Market BUY
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

    # Limit SELL
    python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 70000

    # Stop-Market BUY (bonus order type)
    python cli.py --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 60000

    # Debug mode (verbose logs to console)
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --log-level DEBUG
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from typing import Optional

from bot.client import BinanceConfigError, BinanceFuturesClient, BinanceAPIError, BinanceNetworkError
from bot.logging_config import setup_logging, get_logger
from bot.orders import (
    OrderResult,
    place_limit_order,
    place_market_order,
    place_stop_market_order,
)
from bot.validators import (
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_stop_price,
    validate_symbol,
)

# ─────────────────────────────────────────────────────────────────────────────
#  Colours (degrade gracefully on non-ANSI terminals)
# ─────────────────────────────────────────────────────────────────────────────
try:
    import os
    _USE_COLOUR = sys.stdout.isatty() and os.name != "nt"
except Exception:
    _USE_COLOUR = False

GREEN  = "\033[92m" if _USE_COLOUR else ""
RED    = "\033[91m" if _USE_COLOUR else ""
YELLOW = "\033[93m" if _USE_COLOUR else ""
CYAN   = "\033[96m" if _USE_COLOUR else ""
BOLD   = "\033[1m"  if _USE_COLOUR else ""
RESET  = "\033[0m"  if _USE_COLOUR else ""


# ─────────────────────────────────────────────────────────────────────────────
#  Display helpers
# ─────────────────────────────────────────────────────────────────────────────

def _separator(char: str = "─", width: int = 60) -> str:
    return char * width


def print_order_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str],
    stop_price: Optional[str],
) -> None:
    """Print a formatted summary of the order about to be placed."""
    print()
    print(f"{BOLD}{CYAN}{_separator('═')}{RESET}")
    print(f"{BOLD}  📋  ORDER REQUEST SUMMARY{RESET}")
    print(f"{CYAN}{_separator()}{RESET}")
    print(f"  Symbol      : {BOLD}{symbol}{RESET}")
    print(f"  Side        : {GREEN if side == 'BUY' else RED}{BOLD}{side}{RESET}")
    print(f"  Order Type  : {YELLOW}{order_type}{RESET}")
    print(f"  Quantity    : {quantity}")
    if price:
        print(f"  Price       : {price}")
    if stop_price:
        print(f"  Stop Price  : {stop_price}")
    print(f"{CYAN}{_separator('─')}{RESET}")


def print_order_result(result: OrderResult) -> None:
    """Print a formatted order response."""
    if result.success:
        print(f"\n{GREEN}{BOLD}  ✅  ORDER PLACED SUCCESSFULLY{RESET}")
        print(f"{CYAN}{_separator()}{RESET}")
        print(f"  Order ID        : {BOLD}{result.order_id}{RESET}")
        print(f"  Client Order ID : {result.client_order_id}")
        print(f"  Symbol          : {result.symbol}")
        print(f"  Side            : {result.side}")
        print(f"  Type            : {result.order_type}")
        print(f"  Status          : {YELLOW}{result.status}{RESET}")
        print(f"  Orig Qty        : {result.orig_qty}")
        print(f"  Executed Qty    : {result.executed_qty}")

        avg = result.avg_price
        if avg and avg != "0" and avg != "0.00000000":
            print(f"  Avg Fill Price  : {avg}")

        if result.price and result.price not in ("0", "0.00000000"):
            print(f"  Limit Price     : {result.price}")

        if result.stop_price and result.stop_price not in ("0", "0.00000000"):
            print(f"  Stop Price      : {result.stop_price}")

        if result.time_in_force:
            print(f"  Time In Force   : {result.time_in_force}")

        if result.transact_time:
            ts = datetime.fromtimestamp(result.transact_time / 1000, tz=timezone.utc)
            print(f"  Timestamp (UTC) : {ts.strftime('%Y-%m-%d %H:%M:%S')}")

        print(f"{CYAN}{_separator('═')}{RESET}\n")
    else:
        print(f"\n{RED}{BOLD}  ❌  ORDER FAILED{RESET}")
        print(f"{RED}{_separator()}{RESET}")
        print(f"  Error : {result.error_message}")
        print(f"{RED}{_separator('═')}{RESET}\n")


# ─────────────────────────────────────────────────────────────────────────────
#  Argument parser
# ─────────────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description=(
            "Binance Futures Testnet (USDT-M) Trading Bot\n"
            "Place MARKET, LIMIT, or STOP_MARKET orders from the command line."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  Market BUY:
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

  Limit SELL:
    python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 70000

  Stop-Market BUY:
    python cli.py --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 60000
        """,
    )

    parser.add_argument(
        "--symbol", "-s",
        required=True,
        help="Trading pair symbol, e.g. BTCUSDT",
    )
    parser.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL", "buy", "sell"],
        help="Order side: BUY or SELL",
    )
    parser.add_argument(
        "--type", "-t",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT", "STOP_MARKET", "market", "limit", "stop_market"],
        help="Order type: MARKET, LIMIT, or STOP_MARKET",
    )
    parser.add_argument(
        "--quantity", "-q",
        required=True,
        help="Order quantity (e.g. 0.001)",
    )
    parser.add_argument(
        "--price", "-p",
        default=None,
        help="Limit price — required for LIMIT orders (e.g. 70000)",
    )
    parser.add_argument(
        "--stop-price",
        dest="stop_price",
        default=None,
        help="Stop trigger price — required for STOP_MARKET orders (e.g. 60000)",
    )
    parser.add_argument(
        "--time-in-force",
        dest="time_in_force",
        default="GTC",
        choices=["GTC", "IOC", "FOK"],
        help="Time-in-force for LIMIT orders (default: GTC)",
    )
    parser.add_argument(
        "--reduce-only",
        dest="reduce_only",
        action="store_true",
        default=False,
        help="Mark order as reduce-only (closes an existing position)",
    )
    parser.add_argument(
        "--log-level",
        dest="log_level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity (default: INFO). Use DEBUG for full request/response logs.",
    )
    parser.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_true",
        default=False,
        help="Validate inputs and print the order summary without actually placing the order.",
    )

    return parser


# ─────────────────────────────────────────────────────────────────────────────
#  Main
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # Initialise logging first so all subsequent output is captured
    setup_logging(level=args.log_level)
    logger = get_logger("cli")

    logger.info("CLI invoked with args: %s", vars(args))

    # ── Input validation ────────────────────────────────────────────────────
    errors: list[str] = []
    symbol = order_type = side = quantity = price = stop_price = None

    try:
        symbol = validate_symbol(args.symbol)
    except ValueError as e:
        errors.append(str(e))

    try:
        side = validate_side(args.side)
    except ValueError as e:
        errors.append(str(e))

    try:
        order_type = validate_order_type(args.order_type)
    except ValueError as e:
        errors.append(str(e))

    try:
        quantity = validate_quantity(args.quantity)
    except ValueError as e:
        errors.append(str(e))

    # Price and stop-price validation requires a valid order_type
    if order_type:
        try:
            price = validate_price(args.price, order_type)
        except ValueError as e:
            errors.append(str(e))

        try:
            stop_price = validate_stop_price(args.stop_price, order_type)
        except ValueError as e:
            errors.append(str(e))

    if errors:
        print(f"\n{RED}{BOLD}  ⚠️  INPUT VALIDATION ERRORS{RESET}")
        for err in errors:
            print(f"  • {err}")
        print()
        parser.print_usage()
        sys.exit(1)

    # ── Print order summary ─────────────────────────────────────────────────
    print_order_summary(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
    )

    if args.dry_run:
        print(f"{YELLOW}  [DRY RUN] No order was placed.{RESET}\n")
        sys.exit(0)

    # ── Create client ───────────────────────────────────────────────────────
    try:
        client = BinanceFuturesClient()
    except BinanceConfigError as e:
        print(f"\n{RED}{BOLD}  ⚠️  CONFIGURATION ERROR{RESET}")
        print(f"  {e}")
        print(
            f"\n  {YELLOW}Please edit the .env file and add your testnet credentials.{RESET}\n"
        )
        logger.error("Configuration error: %s", e)
        sys.exit(1)

    # ── Dispatch to correct order function ──────────────────────────────────
    result: OrderResult

    if order_type == "MARKET":
        result = place_market_order(
            client=client,
            symbol=symbol,
            side=side,
            quantity=quantity,
            reduce_only=args.reduce_only,
        )
    elif order_type == "LIMIT":
        result = place_limit_order(
            client=client,
            symbol=symbol,
            side=side,
            quantity=quantity,
            price=price,
            time_in_force=args.time_in_force,
            reduce_only=args.reduce_only,
        )
    elif order_type == "STOP_MARKET":
        result = place_stop_market_order(
            client=client,
            symbol=symbol,
            side=side,
            quantity=quantity,
            stop_price=stop_price,
            reduce_only=args.reduce_only,
        )
    else:
        # Should never reach here given argparse choices, but be safe
        print(f"{RED}Unsupported order type: {order_type}{RESET}")
        sys.exit(1)

    # ── Print result ────────────────────────────────────────────────────────
    print_order_result(result)
    sys.exit(0 if result.success else 1)


if __name__ == "__main__":
    main()
