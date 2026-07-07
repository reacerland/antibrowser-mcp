import pytest

from antibrowser.server import build_server


@pytest.mark.asyncio
async def test_build_server_registers_all_tools():
    mcp = build_server()
    tools = await mcp.list_tools()
    names = {t.name for t in tools}
    expected = {
        "navigate", "snapshot", "click", "fill", "press", "scroll",
        "get_text", "back", "forward", "set_headed", "set_humanize", "close",
    }
    assert expected.issubset(names), f"missing: {expected - names}"
    assert len(names) == 12
