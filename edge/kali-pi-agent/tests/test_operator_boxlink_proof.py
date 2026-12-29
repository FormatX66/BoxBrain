"""Fail closed unless the saved BoxLink returns a matching SSH proof."""
import unittest
from unittest.mock import Mock, patch

from boxbrain.operator_console import OperatorConsole

ITEM = {
    "target_id": "BB-TARGET-TEST01",
    "friendly_name": "Fixture",
    "connections": [{
        "connection_type": "boxlink-ssh", "address": "192.168.50.23",
        "status": "available", "id": "fixture-path"
    }],
}
VALID = {"address": "192.168.50.23", "connected": True, "transport": "boxlink-ssh"}


class OperatorBoxLinkProofTests(unittest.TestCase):
    def check_probe(self, diagnostics):
        console = OperatorConsole("/fixture-not-used", diagnostics=diagnostics)
        with patch("boxbrain.operator_console.update_link_connection") as update, \
             patch.object(console, "_remember_windows_access") as remember, \
             patch("boxbrain.operator_console.socket.create_connection") as tcp:
            result = console._probe(ITEM, preferred_connection="boxlink")
        return result, update, remember, tcp

    def test_open_tcp_port_is_not_authenticated_boxlink(self):
        result, update, remember, tcp = self.check_probe(None)
        self.assertFalse(result[0])
        tcp.assert_not_called()
        remember.assert_not_called()
        self.assertEqual(update.call_args.kwargs["status"], "offline")

    def test_failed_or_mismatched_receipts_are_not_connected(self):
        for receipt in (None, {"connected": False}, {**VALID, "address": "192.168.50.24"},
                        {**VALID, "transport": "tcp"}):
            with self.subTest(receipt=receipt):
                result, update, remember, tcp = self.check_probe(Mock(probe=Mock(return_value=receipt)))
                self.assertFalse(result[0])
                remember.assert_not_called()
                tcp.assert_not_called()
                self.assertEqual(update.call_args.kwargs["status"], "offline")

    def test_matching_ssh_receipt_establishes_connection(self):
        diagnostic = Mock(probe=Mock(return_value=VALID))
        result, update, remember, tcp = self.check_probe(diagnostic)
        self.assertTrue(result[0])
        self.assertEqual(diagnostic.probe.call_args.args[0], "192.168.50.23")
        self.assertEqual(update.call_args.kwargs["status"], "connected")
        remember.assert_called_once()
        tcp.assert_not_called()


if __name__ == "__main__":
    unittest.main()
