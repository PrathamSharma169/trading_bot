"""
client.py
Low-level Binance Futures USDT-M REST API client.

Responsibilities:
  - Load credentials from environment / .env file
  - Sign requests with HMAC-SHA256
  - Make authenticated HTTP requests
  - Log raw request/response payloads
  - Raise structured exceptions on API or network errors
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time
import urllib.parse
from typing import Any, Dict, Optional

import requests
from dotenv import load_dotenv

from .logging_config import get_logger

# Load .env from the project root (two levels up from this file)
_ENV_PATH = os.path.join(os.path.dirname(__file__), "..", ".env")
load_dotenv(dotenv_path=_ENV_PATH)

logger = get_logger(__name__)

# --------------------------------------------------------------------------- #
#  Custom exceptions
# --------------------------------------------------------------------------- #


class BinanceAPIError(Exception):
    """Raised when the Binance API returns a non-2xx status or an error body."""

    def __init__(self, status_code: int, code: int, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"[HTTP {status_code}] Binance error {code}: {message}")


class BinanceNetworkError(Exception):
    """Raised on connection / timeout failures."""


class BinanceConfigError(Exception):
    """Raised when API credentials are missing or invalid."""


# --------------------------------------------------------------------------- #
#  Client
# --------------------------------------------------------------------------- #


class BinanceFuturesClient:
    """
    Thin wrapper around the Binance Futures USDT-M REST API.

    Usage:
        client = BinanceFuturesClient()
        response = client.new_order(symbol="BTCUSDT", side="BUY",
                                    order_type="MARKET", quantity="0.001")
    """

    # Futures USDT-M endpoints
    _ORDER_ENDPOINT = "/fapi/v1/order"
    _PING_ENDPOINT = "/fapi/v1/ping"
    _TIME_ENDPOINT = "/fapi/v1/time"

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: int = 10,
    ) -> None:
        self._api_key = api_key or os.getenv("BINANCE_API_KEY", "")
        self._api_secret = api_secret or os.getenv("BINANCE_API_SECRET", "")
        self._base_url = (
            base_url
            or os.getenv("BINANCE_BASE_URL", "https://testnet.binancefuture.com")
        ).rstrip("/")
        self._timeout = timeout
        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        self._validate_config()
        logger.info("BinanceFuturesClient initialized. Base URL: %s", self._base_url)

    # ---------------------------------------------------------------------- #
    #  Internal helpers
    # ---------------------------------------------------------------------- #

    def _validate_config(self) -> None:
        if not self._api_key or self._api_key == "your_testnet_api_key_here":
            raise BinanceConfigError(
                "BINANCE_API_KEY is not set. "
                "Please add your testnet API key to the .env file."
            )
        if not self._api_secret or self._api_secret == "your_testnet_api_secret_here":
            raise BinanceConfigError(
                "BINANCE_API_SECRET is not set. "
                "Please add your testnet API secret to the .env file."
            )

    def _sign(self, params: Dict[str, Any]) -> str:
        """Generate HMAC-SHA256 signature for the given parameter dict."""
        query_string = urllib.parse.urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return signature

    def _timestamp(self) -> int:
        """Current UTC timestamp in milliseconds."""
        return int(time.time() * 1000)

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = False,
    ) -> Dict[str, Any]:
        """
        Make an HTTP request to the Binance Futures API.

        Args:
            method:   HTTP verb ("GET" or "POST").
            endpoint: API path, e.g. "/fapi/v1/order".
            params:   Query / body parameters.
            signed:   Whether to append timestamp + signature.

        Returns:
            Parsed JSON response as a dict.

        Raises:
            BinanceAPIError:     Non-2xx response or Binance error payload.
            BinanceNetworkError: Connection / timeout issue.
        """
        params = dict(params or {})

        if signed:
            params["timestamp"] = self._timestamp()
            params["signature"] = self._sign(params)

        url = self._base_url + endpoint

        # Log outgoing request (mask secret fields)
        safe_params = {
            k: ("***" if k == "signature" else v) for k, v in params.items()
        }
        logger.debug(
            "REQUEST  %s %s  params=%s", method.upper(), url, safe_params
        )

        try:
            if method.upper() == "GET":
                response = self._session.get(url, params=params, timeout=self._timeout)
            else:  # POST
                response = self._session.post(url, data=params, timeout=self._timeout)
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s %s", method, url)
            raise BinanceNetworkError(
                f"Request timed out after {self._timeout}s: {exc}"
            ) from exc
        except requests.exceptions.ConnectionError as exc:
            logger.error("Connection error: %s %s | %s", method, url, exc)
            raise BinanceNetworkError(f"Connection error: {exc}") from exc
        except requests.exceptions.RequestException as exc:
            logger.error("Unexpected request error: %s", exc)
            raise BinanceNetworkError(f"Network error: {exc}") from exc

        logger.debug(
            "RESPONSE %s %s  status=%d  body=%s",
            method.upper(),
            url,
            response.status_code,
            response.text[:2000],  # truncate very large bodies
        )

        # Parse JSON
        try:
            data = response.json()
        except ValueError:
            logger.error(
                "Non-JSON response (HTTP %d): %s", response.status_code, response.text
            )
            raise BinanceAPIError(
                response.status_code, -1, f"Non-JSON response: {response.text[:200]}"
            )

        # Binance error body: {"code": <negative int>, "msg": "..."}
        if isinstance(data, dict) and "code" in data and data["code"] < 0:
            logger.error(
                "Binance API error | HTTP %d | code=%s | msg=%s",
                response.status_code,
                data.get("code"),
                data.get("msg"),
            )
            raise BinanceAPIError(
                response.status_code,
                data["code"],
                data.get("msg", "Unknown error"),
            )

        if not response.ok:
            logger.error(
                "HTTP error %d: %s", response.status_code, response.text[:500]
            )
            raise BinanceAPIError(
                response.status_code,
                response.status_code,
                f"HTTP {response.status_code}: {response.text[:200]}",
            )

        return data

    # ---------------------------------------------------------------------- #
    #  Public API methods
    # ---------------------------------------------------------------------- #

    def ping(self) -> bool:
        """Return True if the testnet server is reachable."""
        try:
            self._request("GET", self._PING_ENDPOINT)
            logger.info("Ping successful.")
            return True
        except (BinanceAPIError, BinanceNetworkError) as exc:
            logger.warning("Ping failed: %s", exc)
            return False

    def get_server_time(self) -> int:
        """Return server time in milliseconds."""
        data = self._request("GET", self._TIME_ENDPOINT)
        return data.get("serverTime", 0)

    def new_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        price: Optional[str] = None,
        stop_price: Optional[str] = None,
        time_in_force: str = "GTC",
        reduce_only: bool = False,
    ) -> Dict[str, Any]:
        """
        Place a new futures order.

        Args:
            symbol:        Trading pair, e.g. "BTCUSDT".
            side:          "BUY" or "SELL".
            order_type:    "MARKET", "LIMIT", or "STOP_MARKET".
            quantity:      Order quantity as a string.
            price:         Limit price (required for LIMIT orders).
            stop_price:    Stop price (required for STOP_MARKET orders).
            time_in_force: "GTC", "IOC", "FOK" (used for LIMIT orders).
            reduce_only:   Whether the order reduces an existing position only.

        Returns:
            Raw order response dict from Binance.

        Raises:
            BinanceAPIError, BinanceNetworkError.
        """
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }

        if order_type == "LIMIT":
            if not price:
                raise ValueError("price is required for LIMIT orders.")
            params["price"] = price
            params["timeInForce"] = time_in_force

        if order_type == "STOP_MARKET":
            if not stop_price:
                raise ValueError("stop_price is required for STOP_MARKET orders.")
            params["stopPrice"] = stop_price

        if reduce_only:
            params["reduceOnly"] = "true"

        logger.info(
            "Placing order | symbol=%s side=%s type=%s qty=%s price=%s stopPrice=%s",
            symbol,
            side,
            order_type,
            quantity,
            price,
            stop_price,
        )

        response = self._request("POST", self._ORDER_ENDPOINT, params=params, signed=True)

        logger.info(
            "Order placed successfully | orderId=%s status=%s executedQty=%s",
            response.get("orderId"),
            response.get("status"),
            response.get("executedQty"),
        )

        return response
