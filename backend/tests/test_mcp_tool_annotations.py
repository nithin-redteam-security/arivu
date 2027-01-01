"""MCP tool registration + annotation tests for the Arivu MCP server.

Runs without network or database access: importing the server module only
registers the tools; no tool is invoked and no API call is made.
"""

import asyncio

import pytest

from mcp_server import server

READ_ONLY = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}
WRITE = {
    "readOnlyHint": False,
    "destructiveHint": False,
    "idempotentHint": False,
    "openWorldHint": False,
}

EXPECTED_ANNOTATIONS = {
    "arivu_search": READ_ONLY,
    "arivu_read_document": READ_ONLY,
    "arivu_ask": READ_ONLY,
    "arivu_graph_search": READ_ONLY,
    "arivu_list_notes": READ_ONLY,
    "arivu_save_note": WRITE,
}


def _registered_tools():
    return {tool.name: tool for tool in asyncio.run(server.mcp.list_tools())}


def _hint(annotations, camel_name):
    # mcp 1.x exposes camelCase fields; newer SDKs may use snake_case.
    snake_name = "".join(
        f"_{ch.lower()}" if ch.isupper() else ch for ch in camel_name
    )
    return getattr(annotations, camel_name, getattr(annotations, snake_name, None))


def test_all_six_tools_registered():
    assert set(_registered_tools()) == set(EXPECTED_ANNOTATIONS)


@pytest.mark.parametrize("tool_name", sorted(EXPECTED_ANNOTATIONS))
def test_tool_annotations(tool_name):
    tool = _registered_tools()[tool_name]
    assert tool.annotations is not None, f"{tool_name} has no annotations"
    for hint_name, expected in EXPECTED_ANNOTATIONS[tool_name].items():
        assert _hint(tool.annotations, hint_name) is expected, (
            f"{tool_name}.{hint_name} should be {expected}"
        )
