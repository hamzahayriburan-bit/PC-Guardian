import unittest
from unittest.mock import Mock
from desktop import Desktop


class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.view = Desktop.__new__(Desktop)
        self.view.admin = True
        self.view.app = self.app = Mock()
        self.view.core = Mock()
        self.app.snapshot = {"day": "2026-12-26"}
        self.app.pending = self.app.busy = False
        self.command = dict(action="subtract", day="2026-12-26", minutes=10, category="gaming")

    def test_budget_routes(self):
        self.view.handle(self.command)
        self.app.call.assert_called_once_with("subtract", 10, True)
        self.view.handle(dict(self.command, action="limit", category="everyday"))
        self.app.call.assert_called_with("limit", 10, False)

    def test_busy_or_stale(self):
        self.app.busy = "add"
        self.view.handle(self.command)
        self.app.busy = False
        self.view.handle(dict(self.command, day="2026-12-25"))
        self.app.call.assert_not_called()
        self.assertEqual(self.view.core.PostWebMessageAsJson.call_count, 2)

    def test_request_routes(self):
        self.view.admin = False
        self.view.handle(dict(action="ask", category="gaming", minutes=30, reason="finish match"))
        self.app.games.ask.assert_called_once_with(30,"finish match")
        self.app.tracker.ask.assert_not_called()

    def test_login_required(self):
        self.app.credentials = None
        self.view.handle(self.command)
        self.app.call.assert_not_called()
