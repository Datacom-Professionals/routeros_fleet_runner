"""Paramiko interactive-shell transport for RouterOS."""

from __future__ import annotations

import re
import socket
import time
import uuid

import paramiko

from transports.base import ExecutionResult, RouterTransport, TransportError

FAILURE_PATTERNS = (
    re.compile(r"(?im)^\s*failure:"),
    re.compile(r"(?im)^\s*syntax error"),
    re.compile(r"(?im)^\s*expected end of command"),
    re.compile(r"(?im)^\s*no such item"),
    re.compile(r"(?im)^\s*bad command name"),
    re.compile(r"(?im)^\s*input does not match"),
    re.compile(r"(?im)^\s*invalid value"),
    re.compile(r"(?im)^\s*not enough permissions"),
    re.compile(r"(?im)^\s*action failed"),
)
RENDERED_PROMPT_PATTERN = re.compile(r"\[[^\r\n]+\]\s*>\s*$")
ANSI_ESCAPE_PATTERN = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|.)")


def clean_terminal_output(value: str | None) -> str:
    """Render terminal control/redraw output as readable plain text."""
    if not value:
        return ""
    value = ANSI_ESCAPE_PATTERN.sub("", value)
    rendered: list[str] = []
    line: list[str] = []
    cursor = 0

    for character in value:
        if character == "\r":
            cursor = 0
        elif character == "\n":
            rendered.append("".join(line).rstrip())
            line = []
            cursor = 0
        elif character == "\b":
            if cursor:
                cursor -= 1
        elif character == "\t" or character >= " ":
            if cursor < len(line):
                line[cursor] = character
            else:
                if cursor > len(line):
                    line.extend(" " * (cursor - len(line)))
                line.append(character)
            cursor += 1
    if line:
        rendered.append("".join(line).rstrip())

    # Screen initialization can produce large runs of empty rows.
    compact: list[str] = []
    blank_count = 0
    for item in rendered:
        if "__RFR_DONE_" in item:
            break
        if item:
            blank_count = 0
            compact.append(item)
        else:
            blank_count += 1
            if blank_count <= 2:
                compact.append("")
    return "\n".join(compact).strip()


class SSHTransport(RouterTransport):
    """Execute RouterOS input through an SSH interactive shell."""

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        timeout: int = 30,
        host_key_policy: str = "reject",
    ) -> None:
        self.host = host
        self.username = username
        self._password = password
        self.timeout = timeout
        self.host_key_policy = host_key_policy
        self._client: paramiko.SSHClient | None = None
        self._channel: paramiko.Channel | None = None

    def connect(self) -> None:
        client = paramiko.SSHClient()
        client.load_system_host_keys()
        if self.host_key_policy == "auto_add":
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        elif self.host_key_policy == "reject":
            client.set_missing_host_key_policy(paramiko.RejectPolicy())
        else:
            raise TransportError("Invalid SSH host key policy")
        try:
            client.connect(
                hostname=self.host,
                # RouterOS console option +ct disables color and terminal
                # auto-detection, avoiding interactive screen calibration.
                username=f"{self.username}+ct",
                password=self._password,
                timeout=self.timeout,
                auth_timeout=self.timeout,
                banner_timeout=self.timeout,
                look_for_keys=False,
                allow_agent=False,
            )
            # RouterOS performs interactive screen calibration for VT100/xterm
            # terminals and waits for cursor reports that Paramiko does not
            # provide. A dumb terminal produces a stable line-oriented prompt.
            self._channel = client.invoke_shell(term="dumb", width=240, height=40)
            self._channel.settimeout(0.25)
            self._client = client
            self._wait_for_initial_prompt()
        except paramiko.AuthenticationException as exc:
            client.close()
            raise TransportError("SSH authentication failed") from exc
        except (paramiko.SSHException, OSError, socket.error) as exc:
            client.close()
            raise TransportError(f"SSH connection failed: {self._safe_error(exc)}") from exc

    def execute(self, script: str) -> ExecutionResult:
        if self._channel is None:
            raise TransportError("SSH transport is not connected")

        try:
            # RouterOS line editors require terminal Enter (CR), especially on
            # older releases. Logical lines and all non-newline bytes remain
            # unchanged.
            terminal_script = script.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r")
            self._channel.sendall(terminal_script.encode("utf-8"))
            if not terminal_script.endswith("\r"):
                self._channel.sendall(b"\r")
            marker = f"__RFR_DONE_{uuid.uuid4().hex}__"
            self._channel.sendall(f':put "{marker}"\r'.encode("ascii"))
            stdout, stderr = self._read_until_marker(marker.encode("ascii"))
        except socket.timeout as exc:
            raise TransportError("SSH execution timed out", timed_out=True) from exc
        except (paramiko.SSHException, OSError) as exc:
            raise TransportError(f"SSH execution failed: {self._safe_error(exc)}") from exc

        output = self._redact(stdout.decode("utf-8", errors="replace"))
        sentinel_echo = output.find(':put "__RFR_DONE_')
        if sentinel_echo >= 0:
            output = output[:sentinel_echo].rstrip("\r\n")
        else:
            output = "".join(line for line in output.splitlines(keepends=True) if marker not in line)
        error_output = self._redact(stderr.decode("utf-8", errors="replace"))
        detection_text = clean_terminal_output(output + error_output)
        matched = next((p.pattern for p in FAILURE_PATTERNS if p.search(detection_text)), None)
        success = not error_output.strip() and matched is None
        error = None if success else (error_output.strip() or "RouterOS reported a command failure")
        return ExecutionResult(output=output, stderr=error_output, success=success, error=error)

    def disconnect(self) -> None:
        if self._channel is not None:
            self._channel.close()
            self._channel = None
        if self._client is not None:
            self._client.close()
            self._client = None
        self._password = ""

    def _wait_for_initial_prompt(self) -> None:
        """Wait until RouterOS is ready before sending operator input."""
        if self._channel is None:
            raise TransportError("SSH shell channel was not created")
        deadline = time.monotonic() + self.timeout
        output = bytearray()
        last_data = time.monotonic()
        while time.monotonic() < deadline:
            if self._channel.recv_ready():
                chunk = self._channel.recv(65535)
                output.extend(chunk)
                last_data = time.monotonic()
                if len(output) > 1_000_000:
                    del output[:-1_000_000]
            elif (
                self._has_rendered_prompt(output)
                and time.monotonic() - last_data >= 0.2
            ):
                return
            elif self._channel.closed:
                raise TransportError("SSH shell closed before the RouterOS prompt")
            else:
                time.sleep(0.05)
        raise TransportError("Timed out waiting for the RouterOS shell prompt", timed_out=True)

    @staticmethod
    def _has_rendered_prompt(output: bytearray) -> bool:
        """Recognize the final visible prompt after RouterOS terminal controls are applied."""
        rendered = clean_terminal_output(bytes(output).decode("utf-8", errors="replace"))
        return bool(RENDERED_PROMPT_PATTERN.search(rendered))

    def _read_until_marker(self, marker: bytes) -> tuple[bytes, bytes]:
        assert self._channel is not None
        stdout = bytearray()
        stderr = bytearray()
        deadline = time.monotonic() + self.timeout
        marker_line = re.compile(rb"(?:^|[\r\n])" + re.escape(marker) + rb"(?:[\r\n]|$)")

        while time.monotonic() < deadline:
            while self._channel.recv_ready():
                chunk = self._channel.recv(65535)
                stdout.extend(chunk)
            while self._channel.recv_stderr_ready():
                stderr.extend(self._channel.recv_stderr(65535))
            if marker_line.search(stdout):
                return bytes(stdout), bytes(stderr)
            if self._channel.closed:
                return bytes(stdout), bytes(stderr)
            time.sleep(0.05)
        raise socket.timeout()

    def _redact(self, value: str) -> str:
        return value.replace(self._password, "[REDACTED]") if self._password else value

    @staticmethod
    def _safe_error(exc: BaseException) -> str:
        return type(exc).__name__
