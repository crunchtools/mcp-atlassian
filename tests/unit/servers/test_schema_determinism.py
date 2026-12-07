"""Tool definitions must not depend on the process's string-hash seed.

Gateways that pin tool definitions by hash hold a tool again whenever its
published definition changes. A set rendered into a default or description
(e.g. ``",".join(some_set)``) reorders with ``PYTHONHASHSEED`` and so changes
on every restart. These tests render the full tool list in fresh interpreters
under different seeds and require byte-identical output.
"""

import json
import os
import subprocess
import sys

import pytest

_RENDER = """
import asyncio, json
from mcp_atlassian.servers.main import _sanitize_schema_for_compatibility, main_mcp

async def render():
    out = {}
    for tool in await main_mcp.list_tools(run_middleware=False):
        mcp_tool = tool.to_mcp_tool(name=tool.name).model_copy(deep=True)
        _sanitize_schema_for_compatibility(mcp_tool)
        out[tool.name] = mcp_tool.model_dump(mode="json", exclude_none=True)
    return out

print(json.dumps(asyncio.run(render()), sort_keys=True))
"""


def _render_tools(seed: str) -> str:
    env = {**os.environ, "PYTHONHASHSEED": seed}
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", _RENDER],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.mark.parametrize("seeds", [("0", "1"), ("1", "42")])
def test_tool_definitions_identical_across_hash_seeds(seeds: tuple[str, str]) -> None:
    first, second = (_render_tools(seed) for seed in seeds)
    assert "jira_get_issue" in first
    assert first == second


def test_jira_read_tools_publish_sorted_default_fields() -> None:
    """The four read tools that embed the default field list publish it sorted."""
    from mcp_atlassian.jira.constants import DEFAULT_READ_JIRA_FIELDS

    tools = json.loads(_render_tools("7"))
    expected = ",".join(sorted(DEFAULT_READ_JIRA_FIELDS))
    for name in (
        "jira_get_issue",
        "jira_search",
        "jira_get_board_issues",
        "jira_get_sprint_issues",
    ):
        assert tools[name]["inputSchema"]["properties"]["fields"]["default"] == expected
