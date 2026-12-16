"""Tests for the `web_search` tool."""

from __future__ import annotations

import httpx
import pytest
import respx

from blockbrain_mcp.tools.web_search import BRAVE_ENDPOINT, web_search


@pytest.mark.asyncio
async def test_web_search_parses_brave_response(mock_user_context) -> None:
    with respx.mock(assert_all_called=True) as router:
        router.get(BRAVE_ENDPOINT).mock(
            return_value=httpx.Response(
                200,
                json={
                    "web": {
                        "results": [
                            {
                                "title": "MCP OAuth 2.1 Explained",
                                "url": "https://example.com/a",
                                "description": "A guide to MCP OAuth 2.1.",
                            },
                            {
                                "title": "Resource Indicators",
                                "url": "https://example.com/b",
                                "description": "RFC 8707.",
                            },
                        ]
                    }
                },
            )
        )
        result = await web_search(query="mcp oauth", max_results=2)

    assert result.query == "mcp oauth"
    assert len(result.results) == 2
    assert result.results[0].url == "https://example.com/a"
    assert result.results[1].snippet == "RFC 8707."


@pytest.mark.asyncio
async def test_web_search_raises_without_api_key(mock_user_context, monkeypatch) -> None:
    from blockbrain_mcp import config

    config.get_settings.cache_clear()
    monkeypatch.setenv("BRAVE_API_KEY", "")
    try:
        with pytest.raises(RuntimeError, match="BRAVE_API_KEY"):
            await web_search(query="x")
    finally:
        monkeypatch.setenv("BRAVE_API_KEY", "test-brave-key")
        config.get_settings.cache_clear()


def _brave_honoring_count(request: httpx.Request) -> httpx.Response:
    count = int(request.url.params["count"])
    hits = [
        {"title": f"t{i}", "url": f"https://example.com/{i}", "description": ""}
        for i in range(count)
    ]
    return httpx.Response(200, json={"web": {"results": hits}})


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("max_results", "expected"),
    [(0, 1), (-5, 1), (1, 1), (20, 20), (25, 20), (50, 20)],
)
async def test_web_search_clamps_max_results_for_request_and_slice(
    mock_user_context, max_results: int, expected: int
) -> None:
    with respx.mock(assert_all_called=True) as router:
        route = router.get(BRAVE_ENDPOINT).mock(side_effect=_brave_honoring_count)
        result = await web_search(query="x", max_results=max_results)

    assert route.calls.last.request.url.params["count"] == str(expected)
    assert len(result.results) == expected
