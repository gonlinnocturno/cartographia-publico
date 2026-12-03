"""Strict reader for the frontmatter of ``.claude/agents/*.md``.

The permissions of a subagent live in its frontmatter, so the tests that pin them
must read it the way Claude Code does.  A forgiving line-by-line reader can be
fooled (an indented ``tools:`` line overwrote the real one, and a stray ``hooks``
or ``mcpServers`` key went unseen).  This reader rejects:

* a missing opening or closing ``---``;
* duplicate top-level keys;
* indented lines under any key except the ``hooks`` block;
* keys outside ``ALLOWED_KEYS`` (so ``mcpServers``/``skills`` cannot be added
  unnoticed);
* a missing ``tools`` key (without it a subagent inherits every tool, MCP
  servers included).

No YAML dependency on purpose: the gate must not grow a dependency to watch itself.
"""
from __future__ import annotations

ALLOWED_KEYS = frozenset(
    {
        "name",
        "description",
        "tools",
        "disallowedTools",
        "permissionMode",
        "model",
        "isolation",
        "maxTurns",
        "hooks",
    }
)
BLOCK_KEYS = frozenset({"hooks"})


class FrontmatterError(ValueError):
    """Raised when a profile's frontmatter is malformed or unsafe."""


def parse_frontmatter(text: str) -> dict[str, str]:
    """Return ``{key: value}``; the ``hooks`` value is its raw indented block."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise FrontmatterError("profile does not start with '---'")
    fields: dict[str, str] = {}
    current: str | None = None
    closed = False
    for line in lines[1:]:
        if line.strip() == "---":
            closed = True
            break
        if not line.strip():
            continue
        if line[0] in " \t":
            if current not in BLOCK_KEYS:
                raise FrontmatterError(f"indented line outside a block key: {line!r}")
            fields[current] += "\n" + line
            continue
        key, separator, value = line.partition(":")
        key = key.strip()
        if not separator:
            raise FrontmatterError(f"line is not 'key: value': {line!r}")
        if key not in ALLOWED_KEYS:
            raise FrontmatterError(f"unknown frontmatter key: {key}")
        if key in fields:
            raise FrontmatterError(f"duplicate frontmatter key: {key}")
        fields[key] = value.strip()
        current = key
    if not closed:
        raise FrontmatterError("profile frontmatter is not closed with '---'")
    if "tools" not in fields:
        raise FrontmatterError("profile must declare 'tools' explicitly")
    return fields


def tool_set(value: str) -> frozenset[str]:
    """Split a comma-separated tool list into an exact set."""
    return frozenset(item.strip() for item in value.split(",") if item.strip())
