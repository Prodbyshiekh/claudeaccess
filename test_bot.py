"""
Tests for the meme trade bot project.
Run with: pytest test_bot.py -v
"""

import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# ─── chart_engine tests ──────────────────────────────────────────────────────

from chart_engine import (
    calculate_rsi,
    calculate_ema,
    calculate_bollinger_bands,
    categorize_market_behavior,
)


def _flat_series(value: float, length: int = 25) -> pd.Series:
    return pd.Series([value] * length, dtype=float)


def _rising_series(start: float = 1.0, step: float = 0.1, length: int = 25) -> pd.Series:
    return pd.Series([start + i * step for i in range(length)], dtype=float)


def _falling_series(start: float = 3.0, step: float = 0.1, length: int = 25) -> pd.Series:
    return pd.Series([start - i * step for i in range(length)], dtype=float)


class TestCalculateRSI:
    def test_returns_series_same_length(self):
        prices = _rising_series(length=25)
        result = calculate_rsi(prices, period=14)
        assert len(result) == len(prices)

    def test_no_nan_in_output(self):
        prices = _rising_series(length=25)
        result = calculate_rsi(prices, period=14)
        assert not result.isna().any()

    def test_steadily_rising_prices_rsi_above_50(self):
        prices = _rising_series(length=30)
        result = calculate_rsi(prices, period=14)
        # After warm-up, RSI for a purely rising series should be high
        assert result.iloc[-1] > 50

    def test_steadily_falling_prices_rsi_below_50(self):
        prices = _falling_series(length=30)
        result = calculate_rsi(prices, period=14)
        assert result.iloc[-1] < 50

    def test_flat_prices_returns_zeros(self):
        # Flat prices → no gains, no losses → RSI formula gives 0/0 → fillna(0)
        prices = _flat_series(1.0, length=25)
        result = calculate_rsi(prices, period=14)
        assert (result == 0).all()

    def test_rsi_bounded_0_to_100(self):
        for prices in [_rising_series(length=30), _falling_series(length=30)]:
            result = calculate_rsi(prices, period=14)
            assert (result >= 0).all() and (result <= 100).all()


class TestCalculateEMA:
    def test_returns_series_same_length(self):
        prices = _rising_series(length=25)
        result = calculate_ema(prices, period=20)
        assert len(result) == len(prices)

    def test_no_nan_in_output(self):
        prices = _rising_series(length=25)
        result = calculate_ema(prices, period=20)
        assert not result.isna().any()

    def test_ema_tracks_rising_prices(self):
        prices = _rising_series(length=30)
        result = calculate_ema(prices, period=5)
        # EMA should itself be rising
        assert result.iloc[-1] > result.iloc[0]

    def test_flat_prices_ema_equals_price(self):
        prices = _flat_series(5.0, length=30)
        result = calculate_ema(prices, period=10)
        assert abs(result.iloc[-1] - 5.0) < 1e-6


class TestCalculateBollingerBands:
    def test_returns_two_series(self):
        prices = _rising_series(length=25)
        upper, lower = calculate_bollinger_bands(prices, period=20)
        assert len(upper) == len(prices)
        assert len(lower) == len(prices)

    def test_upper_above_lower_after_warmup(self):
        prices = _rising_series(length=30)
        upper, lower = calculate_bollinger_bands(prices, period=20)
        # After warm-up window (index >= period-1), upper > lower
        assert upper.iloc[-1] > lower.iloc[-1]

    def test_no_nan_after_fillna(self):
        prices = _rising_series(length=25)
        upper, lower = calculate_bollinger_bands(prices, period=20)
        assert not upper.isna().any()
        assert not lower.isna().any()

    def test_price_inside_bands_for_moderate_volatility(self):
        prices = _rising_series(length=30)
        upper, lower = calculate_bollinger_bands(prices, period=20)
        latest = prices.iloc[-1]
        assert lower.iloc[-1] <= latest <= upper.iloc[-1]


class TestCategorizeMarketBehavior:
    def _make_rsi(self, value: float) -> pd.Series:
        s = pd.Series([value] * 20)
        return s

    def _make_bands(self, price: float, width: float = 1.0):
        upper = pd.Series([price + width] * 20)
        lower = pd.Series([price - width] * 20)
        return upper, lower

    def test_high_rsi_returns_bullish(self):
        rsi = self._make_rsi(75)
        upper, lower = self._make_bands(1.0)
        result = categorize_market_behavior(rsi, 0.0, 1.0, upper, lower)
        assert result == "bullish"

    def test_low_rsi_returns_bearish(self):
        rsi = self._make_rsi(25)
        upper, lower = self._make_bands(1.0)
        result = categorize_market_behavior(rsi, 0.0, 1.0, upper, lower)
        assert result == "bearish"

    def test_price_above_upper_band_positive_slope_is_bullish(self):
        rsi = self._make_rsi(50)
        upper = pd.Series([1.0] * 20)
        lower = pd.Series([0.5] * 20)
        result = categorize_market_behavior(rsi, 0.01, 1.5, upper, lower)
        assert result == "bullish"

    def test_price_below_lower_band_negative_slope_is_bearish(self):
        rsi = self._make_rsi(50)
        upper = pd.Series([1.0] * 20)
        lower = pd.Series([0.5] * 20)
        result = categorize_market_behavior(rsi, -0.01, 0.3, upper, lower)
        assert result == "bearish"

    def test_neutral_conditions_returns_flat(self):
        rsi = self._make_rsi(50)
        upper, lower = self._make_bands(1.0)
        result = categorize_market_behavior(rsi, 0.0, 1.0, upper, lower)
        assert result == "flat"


# ─── data_storage tests ──────────────────────────────────────────────────────

from data_storage import Base, TokenDiscovery, store_discovered_token


def _make_pair(address: str = "0xABC", price: float = 0.001) -> dict:
    return {
        "pairAddress": address,
        "priceUsd": str(price),
        "liquidity": {"usd": "50000"},
        "volume": {"h24": "100000"},
        "pairCreatedAt": 1700000000000,
        "holders": "12000",
    }


@pytest.fixture()
def in_memory_session(monkeypatch):
    """Patch data_storage to use an isolated in-memory SQLite DB."""
    import data_storage

    test_engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(test_engine)
    TestSession = sessionmaker(bind=test_engine)

    monkeypatch.setattr(data_storage, "engine", test_engine)
    monkeypatch.setattr(data_storage, "SessionLocal", TestSession)

    yield TestSession


class TestStoreDiscoveredToken:
    def test_stores_basic_record(self, in_memory_session):
        store_discovered_token(_make_pair("0x1"))
        session = in_memory_session()
        record = session.query(TokenDiscovery).filter_by(pair_address="0x1").first()
        session.close()
        assert record is not None
        assert record.pair_address == "0x1"

    def test_stores_numeric_fields_correctly(self, in_memory_session):
        store_discovered_token(_make_pair("0x2", price=0.005))
        session = in_memory_session()
        record = session.query(TokenDiscovery).filter_by(pair_address="0x2").first()
        session.close()
        assert abs(record.price_usd - 0.005) < 1e-9
        assert abs(record.liquidity_usd - 50000) < 1e-9
        assert abs(record.volume_24h_usd - 100000) < 1e-9
        assert record.holder_count == 12000

    def test_stores_optional_flags(self, in_memory_session):
        store_discovered_token(
            _make_pair("0x3"),
            is_pumpfun=True,
            cluster_risk_score=0.9,
            safety_flag=True,
            audit_result="GOOD",
            moni_score=85.0,
            social_links_valid=True,
        )
        session = in_memory_session()
        record = session.query(TokenDiscovery).filter_by(pair_address="0x3").first()
        session.close()
        assert record.is_pumpfun is True
        assert abs(record.cluster_risk_score - 0.9) < 1e-6
        assert record.safety_flag is True
        assert record.audit_result == "GOOD"
        assert abs(record.moni_score - 85.0) < 1e-6
        assert record.social_links_valid is True

    def test_stores_multiple_records(self, in_memory_session):
        for i in range(5):
            store_discovered_token(_make_pair(f"0x{i}"))
        session = in_memory_session()
        count = session.query(TokenDiscovery).count()
        session.close()
        assert count == 5

    def test_graceful_failure_on_bad_data(self, in_memory_session):
        """store_discovered_token should not raise even with missing keys."""
        bad_pair = {"pairAddress": "0xBAD"}  # missing required fields
        try:
            store_discovered_token(bad_pair)
        except Exception:
            pytest.fail("store_discovered_token raised unexpectedly on bad data")


# ─── api_client tests ─────────────────────────────────────────────────────────

from api_client import (
    fetch_all_pairs_data,
    fetch_new_pumpfun_tokens,
    fetch_bubblemaps_cluster,
    audit_contract,
    fetch_moni_score,
    fetch_social_metadata,
)


def _mock_response(json_data: dict, status_code: int = 200) -> MagicMock:
    mock = MagicMock()
    mock.status_code = status_code
    mock.json.return_value = json_data
    mock.raise_for_status = MagicMock()
    if status_code >= 400:
        mock.raise_for_status.side_effect = Exception("HTTP error")
    return mock


class TestFetchAllPairsData:
    def test_returns_pairs_list(self):
        pairs = [{"pairAddress": "0xA"}, {"pairAddress": "0xB"}]
        with patch("api_client.requests.get", return_value=_mock_response({"pairs": pairs})):
            result = fetch_all_pairs_data()
        assert result == pairs

    def test_returns_empty_list_on_error(self):
        with patch("api_client.requests.get", side_effect=Exception("network error")):
            result = fetch_all_pairs_data()
        assert result == []


class TestFetchNewPumpfunTokens:
    def test_returns_tokens_list(self):
        tokens = [{"pairAddress": "0xT1"}]
        with patch("api_client.requests.get", return_value=_mock_response({"tokens": tokens})):
            result = fetch_new_pumpfun_tokens()
        assert result == tokens

    def test_returns_empty_list_on_error(self):
        with patch("api_client.requests.get", side_effect=Exception("timeout")):
            result = fetch_new_pumpfun_tokens()
        assert result == []


class TestFetchBubblemapsCluster:
    def test_returns_cluster_data(self):
        data = {"riskScore": 0.3}
        with patch("api_client.requests.get", return_value=_mock_response(data)):
            result = fetch_bubblemaps_cluster("0xABC")
        assert result == data

    def test_returns_empty_dict_on_error(self):
        with patch("api_client.requests.get", side_effect=Exception("timeout")):
            result = fetch_bubblemaps_cluster("0xABC")
        assert result == {}


class TestAuditContract:
    def test_returns_audit_result(self):
        with patch("api_client.requests.get", return_value=_mock_response({"auditResult": "GOOD"})):
            result = audit_contract("0xABC")
        assert result == "GOOD"

    def test_returns_unknown_when_key_missing(self):
        with patch("api_client.requests.get", return_value=_mock_response({})):
            result = audit_contract("0xABC")
        assert result == "UNKNOWN"

    def test_returns_error_on_exception(self):
        with patch("api_client.requests.get", side_effect=Exception("network error")):
            result = audit_contract("0xABC")
        assert result == "ERROR"


class TestFetchMoniScore:
    def test_returns_score(self):
        with patch("api_client.requests.get", return_value=_mock_response({"moniScore": 82.5})):
            result = fetch_moni_score("0xABC")
        assert result == 82.5

    def test_returns_zero_on_missing_key(self):
        with patch("api_client.requests.get", return_value=_mock_response({})):
            result = fetch_moni_score("0xABC")
        assert result == 0.0

    def test_returns_zero_on_exception(self):
        with patch("api_client.requests.get", side_effect=Exception("error")):
            result = fetch_moni_score("0xABC")
        assert result == 0.0


class TestFetchSocialMetadata:
    def test_returns_social_links(self):
        links = {"twitter": "https://x.com/token", "telegram": None}
        with patch("api_client.requests.get", return_value=_mock_response({"socialLinks": links})):
            result = fetch_social_metadata("0xABC")
        assert result == links

    def test_returns_null_links_on_missing_key(self):
        with patch("api_client.requests.get", return_value=_mock_response({})):
            result = fetch_social_metadata("0xABC")
        assert result == {"twitter": None, "telegram": None}

    def test_returns_null_links_on_exception(self):
        with patch("api_client.requests.get", side_effect=Exception("error")):
            result = fetch_social_metadata("0xABC")
        assert result == {"twitter": None, "telegram": None}


# ─── trading_api tests ────────────────────────────────────────────────────────

from trading_api import execute_trade


class TestExecuteTrade:
    def test_successful_buy(self):
        resp = {"order_id": "ORD123", "status": "filled"}
        with patch("trading_api.requests.post", return_value=_mock_response(resp)):
            result = execute_trade("0xABC", "buy", 100)
        assert result["order_id"] == "ORD123"
        assert result["status"] == "filled"

    def test_successful_sell(self):
        resp = {"order_id": "ORD456", "status": "filled"}
        with patch("trading_api.requests.post", return_value=_mock_response(resp)):
            result = execute_trade("0xABC", "sell", 50)
        assert result["status"] == "filled"

    def test_returns_error_dict_on_exception(self):
        with patch("trading_api.requests.post", side_effect=Exception("connection refused")):
            result = execute_trade("0xABC", "buy", 100)
        assert result["status"] == "error"
        assert "connection refused" in result["reason"]

    def test_post_payload_contains_required_fields(self):
        resp = {"order_id": "X", "status": "ok"}
        with patch("trading_api.requests.post", return_value=_mock_response(resp)) as mock_post:
            execute_trade("0xDEF", "buy", 200, order_type="limit", price=0.05)
            _, kwargs = mock_post.call_args
            payload = kwargs["json"]
        assert payload["pair_address"] == "0xDEF"
        assert payload["action"] == "buy"
        assert payload["amount"] == 200
        assert payload["order_type"] == "limit"
        assert payload["price"] == 0.05

    def test_authorization_header_sent(self):
        resp = {"order_id": "Y", "status": "ok"}
        with patch("trading_api.requests.post", return_value=_mock_response(resp)) as mock_post:
            execute_trade("0xABC", "buy", 100)
            _, kwargs = mock_post.call_args
        assert "Authorization" in kwargs["headers"]
