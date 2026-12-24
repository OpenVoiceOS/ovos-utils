"""The network checks end when a host accepts the connection and never answers."""
import socket
import threading
import time
from unittest.mock import patch

import pytest

from ovos_utils import network_utils

LIMIT = 20  # seconds; is_connected_http asks two hosts, one after the other


@pytest.fixture
def silent_host():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(8)
        yield "http://127.0.0.1:%d" % server.getsockname()[1]


@pytest.mark.parametrize("check, expected", [
    ("is_connected_http", False),
    ("get_external_ip", "0.0.0.0"),
    ("check_captive_portal", False),
])
def test_a_silent_host_does_not_block(silent_host, check, expected):
    config = {"web_url": silent_host, "web_url_secondary": silent_host,
              "ip_url": silent_host, "captive_portal_url": silent_host}
    result = []
    with patch.object(network_utils, "get_network_tests_config",
                      return_value=config):
        thread = threading.Thread(
            target=lambda: result.append(getattr(network_utils, check)()),
            daemon=True)
        start = time.monotonic()
        thread.start()
        thread.join(LIMIT)
        elapsed = time.monotonic() - start
    assert not thread.is_alive(), f"{check} still waits after {LIMIT} seconds"
    assert elapsed < LIMIT
    assert result == [expected]
