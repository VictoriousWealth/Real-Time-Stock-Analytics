import unittest
from unittest.mock import patch, PropertyMock

import pandas as pd

import app


class DashboardTests(unittest.TestCase):
    @patch("app.yf.Ticker")
    def test_transient_empty_history(self, ticker):
        frame = pd.DataFrame({"Close": [12], "Volume": [40]})
        ticker.history.side_effect = [pd.DataFrame(), frame]
        self.assertIs(app.history(ticker), frame)
        self.assertEqual(ticker.history.call_count, 2)

    def test_readiness(self):
        self.assertEqual(app.server.test_client().get("/healthz").json, {"status": "ok"})

    @patch("app.yf.Ticker")
    def test_invalid_inputs_do_not_trigger_market_requests(self, ticker):
        app.update_single("UNKNOWN")
        self.assertIn("different", app.update_compare("AAPL", "AAPL")[1])
        ticker.assert_not_called()

    @patch("app.yf.Ticker")
    def test_missing_history(self, ticker):
        ticker.return_value.history.return_value = pd.DataFrame()
        self.assertFalse(app.update_single("AAPL")[0]["data"])
        ticker.return_value.history.side_effect = TimeoutError
        self.assertFalse(app.update_compare("AAPL", "MSFT")[0]["data"])

    @patch("app.yf.Ticker")
    def test_failed_fundamentals_do_not_break_charts(self, ticker):
        tk = ticker.return_value
        tk.history.return_value = pd.DataFrame(
            {"Close": [10, 12], "Volume": [30, 40]}, index=pd.date_range("2026-01-01", periods=2)
        )
        type(tk).info = PropertyMock(side_effect=TimeoutError)
        tk.news = [{"content": {"title": "News", "canonicalUrl": {"url": "https://example.org"}}}]
        price, volume, _, news = app.update_single("MSFT")
        self.assertEqual(list(price.data[0].y), [10, 12])
        self.assertEqual(list(volume.data[0].y), [30, 40])
        self.assertIn("News", str(news))
        self.assertEqual(len(app.update_compare("MSFT", "AAPL")[0].data), 2)
