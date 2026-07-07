"""FastMCP server wiring: build_server() registers all tools, main() runs."""
from __future__ import annotations

from fastmcp import FastMCP

from . import tools


def build_server() -> FastMCP:
    """Construct a FastMCP instance with all antibrowser tools registered."""
    mcp = FastMCP("antibrowser")

    @mcp.tool(description="Navigate the browser to a URL.")
    async def navigate(url: str) -> dict:
        return await tools.navigate(url)

    @mcp.tool(description="Capture an indexed accessibility tree snapshot of the current page. Indices are valid until the next navigation or snapshot.")
    async def snapshot(viewport_only: bool = True) -> dict:
        return await tools.snapshot(viewport_only=viewport_only)

    @mcp.tool(description="Click the element at snapshot index N. May trigger navigation.")
    async def click(index: int) -> dict:
        return await tools.click(index)

    @mcp.tool(description="Replace the value of an input at snapshot index N with the given text.")
    async def fill(index: int, text: str) -> dict:
        return await tools.fill(index, text)

    @mcp.tool(description="Press a keyboard key (Playwright key name, e.g. 'Enter', 'ArrowDown', 'Control+a').")
    async def press(key: str) -> dict:
        return await tools.press(key)

    @mcp.tool(description="Scroll the page. direction in {up, down, left, right}; amount is wheel ticks (default 3).")
    async def scroll(direction: str, amount: int = 3) -> dict:
        return await tools.scroll(direction, amount)

    @mcp.tool(description="Get text content of element at index N, or the whole page body if index is omitted.")
    async def get_text(index: int | None = None) -> dict:
        return await tools.get_text(index)

    @mcp.tool(description="Go back one step in browser history.")
    async def back() -> dict:
        return await tools.back()

    @mcp.tool(description="Go forward one step in browser history.")
    async def forward() -> dict:
        return await tools.forward()

    @mcp.tool(description="Restart the browser in headed (headed=True) or headless (headed=False) mode. Profile state persists across restart.")
    async def set_headed(headed: bool) -> dict:
        return await tools.set_headed(headed)

    @mcp.tool(description="Restart the browser with humanize on (humanize=True) or off (humanize=False). Useful when a site's bot detection needs more human-like input. Profile state persists across restart.")
    async def set_humanize(humanize: bool) -> dict:
        return await tools.set_humanize(humanize)

    @mcp.tool(description="Close the browser. Next tool call lazy-launches again against the persistent profile.")
    async def close() -> dict:
        return await tools.close()

    return mcp


def main() -> None:
    """Stdio entry point used by main.py and the project script."""
    mcp = build_server()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
