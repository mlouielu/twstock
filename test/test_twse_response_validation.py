import datetime
import unittest
from unittest.mock import Mock, patch

from twstock import stock


class TWSEMonthValidationTest(unittest.TestCase):
    def setUp(self):
        sleep_patcher = patch("twstock.stock.time.sleep")
        self.sleep = sleep_patcher.start()
        self.addCleanup(sleep_patcher.stop)

    @staticmethod
    def response(*dates):
        response = Mock()
        response.json.return_value = {
            "stat": "OK",
            "data": [
                [date, "1", "2", "3", "4", "2", "3", "+0.00", "1", ""]
                for date in dates
            ],
        }
        return response

    @patch("twstock.stock.get_session")
    def test_retries_wrong_month_then_returns_requested_month(self, get_session):
        session = get_session.return_value
        session.get.side_effect = [
            self.response("106/04/20"),
            self.response("106/05/02", "106/05/03"),
        ]
        result = stock.TWSEFetcher().fetch(2017, 5, "2330", retry=2)
        self.assertEqual(
            [row.date for row in result["data"]],
            [datetime.datetime(2017, 5, 2), datetime.datetime(2017, 5, 3)],
        )
        self.assertEqual(session.get.call_count, 2)
        self.sleep.assert_called_once_with(2)
        self.assertEqual(session.get.call_args_list[0], session.get.call_args_list[1])
        self.assertEqual(
            session.get.call_args.kwargs["params"],
            {"date": "20170501", "stockNo": "2330"},
        )

    @patch("twstock.stock.get_session")
    def test_rejects_mixed_month_and_wrong_year(self, get_session):
        session = get_session.return_value
        session.get.side_effect = [
            self.response("106/05/02", "106/06/01"),
            self.response("105/05/02"),
        ]
        result = stock.TWSEFetcher().fetch(2017, 5, "2330", retry=2)
        self.assertEqual(result, {"stat": "", "data": []})
        self.assertEqual(session.get.call_count, 2)
        self.sleep.assert_called_once_with(2)

    @patch("twstock.stock.get_session")
    def test_accepts_empty_success(self, get_session):
        session = get_session.return_value
        session.get.return_value = self.response()
        self.assertEqual(
            stock.TWSEFetcher().fetch(2017, 5, "2330"),
            {"stat": "OK", "data": []},
        )
        self.assertEqual(session.get.call_count, 1)
        self.sleep.assert_not_called()

    @patch("twstock.stock.get_session")
    def test_preserves_non_ok_response(self, get_session):
        session = get_session.return_value
        session.get.return_value.json.return_value = {"stat": "no data"}
        self.assertEqual(
            stock.TWSEFetcher().fetch(2017, 5, "2330"),
            {"stat": "no data", "data": []},
        )
        self.assertEqual(session.get.call_count, 1)
        self.sleep.assert_not_called()

    @patch("twstock.stock.get_session")
    def test_json_error_and_wrong_month_share_retry_budget(self, get_session):
        session = get_session.return_value
        invalid = Mock()
        invalid.json.side_effect = stock.JSONDecodeError("bad", "", 0)
        session.get.side_effect = [
            invalid,
            self.response("106/04/20"),
            self.response("106/05/02"),
        ]
        result = stock.TWSEFetcher().fetch(2017, 5, "2330", retry=3)
        self.assertEqual(
            [row.date for row in result["data"]],
            [datetime.datetime(2017, 5, 2)],
        )
        self.assertEqual(session.get.call_count, 3)
        self.sleep.assert_called_once_with(2)

    @patch("twstock.stock.get_session")
    def test_zero_retry_does_not_fetch_or_sleep(self, get_session):
        self.assertEqual(
            stock.TWSEFetcher().fetch(2017, 5, "2330", retry=0),
            {"stat": "", "data": []},
        )
        get_session.return_value.get.assert_not_called()
        self.sleep.assert_not_called()

    @patch("twstock.stock.get_session")
    def test_accepts_nonempty_requested_month_immediately(self, get_session):
        session = get_session.return_value
        session.get.return_value = self.response("106/05/02")
        result = stock.TWSEFetcher().fetch(2017, 5, "2330")
        self.assertEqual(
            [row.date for row in result["data"]],
            [datetime.datetime(2017, 5, 2)],
        )
        self.assertEqual(session.get.call_count, 1)
        self.sleep.assert_not_called()
