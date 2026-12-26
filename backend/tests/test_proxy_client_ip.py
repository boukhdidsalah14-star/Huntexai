import unittest

from app.ratelimit import client_ip


class ClientIpTests(unittest.TestCase):
    def test_header_is_ignored_by_default(self):
        self.assertEqual(client_ip("10.0.0.1", "1.2.3.4", 0), "10.0.0.1")

    def test_trusted_hop_is_read_from_the_right(self):
        self.assertEqual(client_ip("10.0.0.1", "6.6.6.6, 1.2.3.4", 1), "1.2.3.4")
        self.assertEqual(client_ip("10.0.0.1", "6.6.6.6, 1.2.3.4, 10.0.0.2", 2), "1.2.3.4")

    def test_short_header_falls_back_to_peer(self):
        self.assertEqual(client_ip("10.0.0.1", "", 1), "10.0.0.1")


if __name__ == "__main__":
    unittest.main()
