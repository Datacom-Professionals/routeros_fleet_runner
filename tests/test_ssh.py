"""SSH transport behavior tests with Paramiko doubles."""

import paramiko
import pytest
import re

from transports.ssh import SSHTransport, clean_terminal_output
from transports.base import TransportError


class Channel:
    def __init__(self, output=b"[admin@r] > :put ok\r\nok\r\n[admin@r] > "):
        self.output = output
        self.sent = bytearray()
        self.closed = False

    def settimeout(self, _timeout): pass
    def sendall(self, value):
        self.sent.extend(value)
        match = re.search(rb':put "(__RFR_DONE_[0-9a-f]+__)"\r', value)
        if match:
            self.output += b"\r\n" + match.group(1) + b"\r\n[admin@r] > "
    def recv_ready(self): return bool(self.output)
    def recv(self, _size): value, self.output = self.output, b""; return value
    def recv_stderr_ready(self): return False
    def recv_stderr(self, _size): return b""
    def close(self): self.closed = True


class Client:
    def __init__(self, channel=None, error=None):
        self.channel = channel or Channel()
        self.error = error
        self.shell_options = None
        self.connect_options = None

    def load_system_host_keys(self): pass
    def set_missing_host_key_policy(self, _policy): pass
    def connect(self, **kwargs):
        self.connect_options = kwargs
        if self.error: raise self.error
    def invoke_shell(self, **kwargs):
        self.shell_options = kwargs
        return self.channel
    def close(self): pass


def test_script_is_sent_verbatim(monkeypatch):
    channel = Channel(output=b"[admin@r] > ")
    client = Client(channel)
    monkeypatch.setattr(paramiko, "SSHClient", lambda: client)
    transport = SSHTransport("192.0.2.1", "admin", "secret", 5)
    transport.connect()
    assert client.connect_options["username"] == "admin+ct"
    assert client.shell_options == {"term": "dumb", "width": 240, "height": 40}
    channel.output = b"ok\r\n"
    result = transport.execute(':local x "a b"\n:put $x\n')
    assert bytes(channel.sent).startswith(b':local x "a b"\r:put $x\r')
    assert result.success
    assert "__RFR_DONE_" not in result.output


def test_authentication_failure_is_sanitized(monkeypatch):
    monkeypatch.setattr(
        paramiko, "SSHClient", lambda: Client(error=paramiko.AuthenticationException("secret"))
    )
    with pytest.raises(TransportError, match="authentication failed") as error:
        SSHTransport("192.0.2.1", "admin", "secret").connect()
    assert "secret" not in str(error.value)


def test_terminal_redraws_render_as_one_command_line():
    raw = (
        "[admin@r] > :\x1b[Kp\r"
        "[admin@r] > :p\x1b[Ku\r"
        "[admin@r] > :pu\x1b[Kt\r"
        "[admin@r] > :put\x1b[K\r\n"
        "router-name\r\n"
        "\x1b[9999B[admin@r] > \r\n"
        '[admin@r] > :put "__RFR_DONE_abc__"\r\n'
    )
    assert clean_terminal_output(raw) == (
        "[admin@r] > :put\nrouter-name\n[admin@r] >"
    )


def test_initial_prompt_detection_ignores_trailing_terminal_controls():
    output = bytearray(
        b"MikroTik RouterOS 7.5\r\n"
        b"[scriptuser@fw.griffin.ssp.glc.local] > \x1b[?25h"
    )
    assert SSHTransport._has_rendered_prompt(output)
