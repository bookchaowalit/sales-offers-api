"""The cell's MCP delete tools ask before they call the API (platform-cellkit SPEC-003).

Every generated delete tool is driven in process against an httpx MockTransport API, so no
network or database is touched.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import anyio
import httpx
import pytest
from cellkit.mcp import build_server
from cellkit.spec import load
from mcp.client import Client
from mcp.types import ElicitResult

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = "11111111-1111-4111-8111-111111111111"


def _segment(obj: dict[str, Any]) -> str:
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")


# A JWT-shaped caller token with a ws claim (the kit reads it for display; the mock API ignores it).
TOKEN = f"{_segment({'alg': 'none'})}.{_segment({'ws': WORKSPACE})}.signature-part"
Callback = Any  # an mcp ElicitationFnT, or None for a client without forms
asked: list[str] = []  # the questions the client was shown
auth: list[str] = []  # the Authorization header of every API call


@pytest.fixture(autouse=True)
def ask_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin the default mode, so a caller's EMPIRE_MCP_CONFIRM cannot change the outcome."""
    monkeypatch.setenv("EMPIRE_MCP_CONFIRM", "ask")


def answer(action: str, content: dict[str, Any] | None = None) -> Callback:
    async def callback(ctx: Any, params: Any) -> ElicitResult:
        asked.append(params.message)
        return ElicitResult(action=action, content=content)  # type: ignore[arg-type]

    return callback


VERSION = 3  # the record version the mock preflight reports (kit 1.3.0 names it in the question)
ETAG = (
    "ab" * 32
)  # the record etag the mock preflight reports (kit 2.0.0 binds the delete to it)


def run_deletes(callback: Callback) -> list[tuple[str, str, list[str]]]:
    """Call every delete tool once; return (tool, reply text, API calls) per tool.

    An API call reads "METHOD /path?query", so a DELETE shows the record and expected_version it sent.
    """
    hits: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        query = request.url.query.decode()
        hits.append(
            f"{request.method} {request.url.path}" + (f"?{query}" if query else "")
        )
        auth.append(request.headers.get("Authorization", ""))
        if request.method == "GET":
            return httpx.Response(200, json={"id": 1, "version": VERSION, "etag": ETAG})
        return httpx.Response(204)

    client = httpx.Client(
        base_url="http://cell.test", transport=httpx.MockTransport(handler)
    )
    server = build_server(load(ROOT / "cell.yaml"), client, lambda: TOKEN)

    async def go() -> list[tuple[str, str, list[str]]]:
        out = []
        async with Client(server, elicitation_callback=callback) as c:
            tools = [
                t for t in (await c.list_tools()).tools if t.name.endswith(".delete")
            ]
            assert tools, "cell.yaml declares no deletable resource"
            for tool in tools:
                schema = tool.input_schema["properties"]["id"]
                ident: Any = (
                    1
                    if schema.get("type") == "integer"
                    else "00000000-0000-0000-0000-000000000001"
                )
                hits.clear()
                result = await c.call_tool(tool.name, {"id": ident})
                text = " ".join(getattr(part, "text", "") for part in result.content)
                out.append((tool.name, text, list(hits)))
        return out

    asked.clear()
    auth.clear()
    return anyio.run(go)


def test_yes_sends_one_delete_per_tool() -> None:
    results = run_deletes(answer("accept", {"confirm": True}))
    for name, text, hits in results:
        # The question reads the record's delete preflight (once per round: 2026-07-28 rebuilds
        # it when answered), then exactly one DELETE of that record at the version and etag named.
        assert hits[0].startswith("GET /v1/"), name
        assert hits[0].endswith("/delete-preflight"), name
        record = hits[0].removeprefix("GET ").removesuffix("/delete-preflight")
        assert record.rsplit("/", 1)[1] in {"1", "00000000-0000-0000-0000-000000000001"}
        assert hits[:-1] == [f"GET {record}/delete-preflight"] * (len(hits) - 1), name
        assert (
            hits[-1]
            == f"DELETE {record}?expected_version={VERSION}&expected_etag={ETAG}"
        ), name
        assert "cancelled" not in text, name
    assert len(asked) == len(results)
    for message in asked:
        assert "This cannot be undone." in message
        assert f"\nWhere: workspace {WORKSPACE}, token " in message
        assert message.endswith(f"\nVersion: {VERSION}, content {ETAG}.")
        assert TOKEN not in message
        assert "signature-part" not in message
    # Every lookup and the confirmed DELETE carry the token whose workspace the question named.
    assert auth == [f"Bearer {TOKEN}"] * sum(len(hits) for _, _, hits in results)


@pytest.mark.parametrize(
    "callback",
    [
        answer("accept", {"confirm": False}),
        answer("decline"),
        answer("cancel"),
    ],
)
def test_no_sends_nothing(callback: Callback) -> None:
    for name, text, hits in run_deletes(callback):
        assert [h for h in hits if not h.startswith("GET ")] == [], name
        assert "cancelled: not confirmed" in text, name


def test_client_without_forms_keeps_old_behaviour() -> None:
    for name, _, hits in run_deletes(None):
        # No form: nothing is looked up and the DELETE carries no version or etag (as before 1.3.0).
        assert len(hits) == 1, name
        assert hits[0].startswith("DELETE /v1/"), name
        assert "?" not in hits[0], name


def test_require_refuses_client_without_forms(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EMPIRE_MCP_CONFIRM", "require")
    for name, text, hits in run_deletes(None):
        assert hits == [], name
        assert "confirmation unavailable" in text, name
