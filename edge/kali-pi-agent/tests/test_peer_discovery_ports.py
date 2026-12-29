"""Peer discovery uses its own bounded port pair, independent of bind ports."""
import unittest
from unittest.mock import Mock, patch

from boxbrain import standalone_discovery as discovery


class PeerDiscoveryPortsTests(unittest.TestCase):
    def test_canonical_and_deployment_pairs(self):
        self.assertEqual(discovery._peer_http_ports("8787,8788"), (8787, 8788))
        self.assertEqual(discovery._peer_http_ports("27881,27882"), (27881, 27882))
        self.assertEqual(discovery._open_ports.__defaults__[0], discovery.DISCOVERY_PORTS)
        self.assertEqual(discovery.DISCOVERY_PORTS, (22, 5985, 5986, *discovery.PEER_HTTP_PORTS))

    def test_invalid_ports_fail_closed(self):
        for invalid in ("", "8787", "8787,8788,8789", "0,27882", "65536,27882",
                        "27881,27881", "22,27882", "5985,27882", "27881,5986",
                        "bad,27882", "-1,27882", "９９９,27882"):
            with self.subTest(value=invalid), self.assertRaises(ValueError):
                discovery._peer_http_ports(invalid)

    def test_site_pair_drives_health_and_report(self):
        site = (27881, 27882)
        host = {"address": "192.168.50.23", "open_ports": list(site)}
        context = {"ssid": "fixture", "address": "192.168.50.2", "prefix_length": 24,
                   "interface": "wlan-fixture"}
        health = {"version": "fixture", "service": "boxbrain-fixture"}
        mode = Mock()
        mode.read_text.return_value = "standalone-local"
        with patch.object(discovery, "MODE_FILE", mode), \
             patch.object(discovery, "PEER_HTTP_PORTS", site, create=True), \
             patch.object(discovery, "DISCOVERY_PORTS", (22, 5985, 5986, *site)), \
             patch.object(discovery, "wifi_context", return_value=context), \
             patch.object(discovery, "_read_allowlist", return_value=set()), \
             patch.object(discovery, "discover_hosts", return_value=[host]), \
             patch.object(discovery, "_boxbrain_health", side_effect=[None, health]) as check, \
             patch.object(discovery, "_version_review", return_value={}), \
             patch.object(discovery, "_refresh_enrolled_hosts"), \
             patch.object(discovery, "_atomic_json"):
            result = discovery.run_once()
        self.assertEqual([call.args[1] for call in check.call_args_list], list(site))
        self.assertEqual(result["policy"]["ports"], [22, 5985, 5986, *site])
        self.assertEqual(result["hosts"][0]["boxbrain"], health)


if __name__ == "__main__":
    unittest.main()
