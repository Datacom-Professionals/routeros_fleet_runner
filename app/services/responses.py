"""Presentation-only formatting for consolidated RouterOS responses."""

from __future__ import annotations

import re
from dataclasses import dataclass

from models import Job, JobTarget, TargetStatus
from transports.ssh import ANSI_ESCAPE_PATTERN

ROUTEROS_PROMPT = re.compile(r"^\[[^\]\r\n]+@[^\]\r\n]+\]\s*>\s?(.*)$")


def _render_terminal(value: str | None) -> str:
    """Resolve terminal redraw controls without compacting response whitespace."""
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
            rendered.append("".join(line))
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
        rendered.append("".join(line))
    return "\n".join(rendered).strip("\n")


def cleaned_response(raw_output: str | None, submitted_script: str) -> str:
    """Remove only provable RouterOS prompts and exact submitted-command echoes."""
    rendered = _render_terminal(raw_output)
    if not rendered:
        return ""

    commands = {
        line
        for line in submitted_script.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        if line
    }
    cleaned: list[str] = []
    for line in rendered.split("\n"):
        match = ROUTEROS_PROMPT.fullmatch(line)
        if not match:
            cleaned.append(line)
            continue
        echo = match.group(1)
        if echo and echo not in commands:
            return rendered
        # An empty prompt or a prompt followed by an exact submitted command is presentation noise.

    return "\n".join(cleaned).strip("\n")


@dataclass(frozen=True)
class DisplayAttempt:
    id: int | None
    number: int
    status: TargetStatus
    output: str
    error: str | None


@dataclass(frozen=True)
class DisplayTarget:
    target: JobTarget
    attempts: tuple[DisplayAttempt, ...]
    latest: DisplayAttempt


def response_targets(job: Job) -> list[DisplayTarget]:
    """Build response-only view data from stored job target and attempt rows."""
    result: list[DisplayTarget] = []
    for target in job.targets:
        attempts = tuple(
            DisplayAttempt(
                id=attempt.id,
                number=attempt.attempt_number,
                status=attempt.status,
                output=cleaned_response(attempt.output, job.script),
                error=attempt.error,
            )
            for attempt in sorted(target.attempts, key=lambda item: item.attempt_number, reverse=True)
        )
        if attempts:
            latest = attempts[0]
        else:
            latest = DisplayAttempt(
                id=None,
                number=target.attempt_count,
                status=target.status,
                output=cleaned_response(target.output, job.script),
                error=target.error,
            )
            attempts = (latest,)
        result.append(DisplayTarget(target=target, attempts=attempts, latest=latest))
    return result


def consolidated_text(job: Job, targets: list[DisplayTarget]) -> str:
    """Format the latest response from every target as readable UTF-8 text."""
    sections: list[str] = []
    rule = "─" * 56
    for item in targets:
        target = item.target
        attempt = item.latest
        status = attempt.status.value.replace("_", " ").title()
        heading = (
            f"{target.owner_snapshot or '—'} | {target.hostname_snapshot} | "
            f"{target.ip_snapshot} | {status}"
        )
        body: list[str] = []
        if attempt.error:
            body.append(f"ERROR: {attempt.error}")
        if attempt.output:
            body.append(attempt.output)
        else:
            body.append("No response output.")
        sections.append(f"{heading}\n" + "\n".join(body))
    return f"\n\n{rule}\n\n".join(sections) + ("\n" if sections else "")
