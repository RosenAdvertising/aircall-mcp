"""In-memory Aircall responses for the discovery and workflow tests."""

from contextlib import asynccontextmanager
import json
from types import SimpleNamespace
from typing import Literal
from urllib.parse import urlsplit

from mcp import Client
from mcp.types import TextContent
import pytest
import requests

from aircall_mcp import server
from aircall_mcp.client import AircallClient


READ_SAMPLES = {
    "get_company": {},
    "list_calls": {"page": 1, "limit": 2, "from_ts": 1704067200, "to_ts": 1704153599},
    "get_call": {"call_id": 42},
    "get_call_transcript": {"call_id": 42},
    "get_call_summary": {"call_id": 42},
    "list_contacts": {"query": "sample"},
    "get_contact": {"contact_id": 42},
    "list_numbers": {},
    "get_number": {"number_id": 42},
    "list_teams": {},
    "get_team": {"team_id": 42},
    "list_users": {},
    "get_user": {"user_id": 42},
    "list_tags": {},
}


class OfflineAircall:
    def __init__(self):
        self.mutations = []
        self.reads = []
        self.pages = {}
        self.failure: tuple[int | Literal["timeout"], str] | None = None

    def request(self, method, url, *, params, json, timeout):
        path = urlsplit(url).path.removeprefix("/v1/")
        if method != "GET":
            self.mutations.append((method, path, json))
            raise AssertionError("Unexpected mutation")
        self.reads.append((path, params))
        if self.failure:
            status, marker = self.failure
            if status == "timeout":
                raise requests.Timeout(marker)
            return self.response(status, {"message": marker, "code": marker})
        page = (params or {}).get("page", 1)
        number = (params or {}).get("number_id")
        if (path, page, number) in self.pages:
            return self.pages[path, page, number]
        if (path, page) in self.pages:
            return self.pages[path, page]
        if path in {"calls", "numbers", "contacts", "users", "teams", "tags"}:
            return self.response(200, {path: [{"id": 42}]})
        return self.response(200, {"id": 42})

    @staticmethod
    def response(status, payload):
        result = requests.Response()
        result.status_code = status
        result._content = json.dumps(payload).encode()
        return result


@pytest.fixture
def offline_aircall(monkeypatch):
    vendor = OfflineAircall()
    client = object.__new__(AircallClient)
    with requests.Session() as session:
        client.session = session
        monkeypatch.setattr(session, "request", vendor.request)
        monkeypatch.setattr(server, "_client", lambda: client)
        yield vendor


@pytest.fixture
def gold_adapter(offline_aircall):
    @asynccontextmanager
    async def factory(contract):
        dates = {"date_from": "2024-01-01", "date_to": "2024-01-02"}
        async with Client(server.mcp, cache=None) as client:

            async def error_probe(code, marker):
                statuses = {
                    "AUTH_FAILED": 401,
                    "PERMISSION_DENIED": 403,
                    "NOT_FOUND": 404,
                    "RATE_LIMITED": 429,
                    "UPSTREAM_ERROR": 500,
                    "TIMEOUT": "timeout",
                    "UNSUPPORTED": 501,
                }
                if code == "VALIDATION_ERROR":
                    result = await client.call_tool("list_calls", {"limit": marker})
                else:
                    offline_aircall.failure = (statuses[code], marker)
                    try:
                        result = await client.call_tool("get_call", {"call_id": 42})
                    finally:
                        offline_aircall.failure = None
                assert result.is_error and len(result.content) == 1
                assert isinstance(result.content[0], TextContent)
                return result.content[0].text

            yield SimpleNamespace(
                server=server.mcp,
                client=client,
                prompt_samples={
                    "call_review": {"call_id": "42"},
                    "missed_call_follow_up": dates,
                    "team_call_report": dates,
                },
                tool_samples=READ_SAMPLES,
                metadata=server.TOOL_METADATA,
                mutations=offline_aircall.mutations,
                error_probe=error_probe,
                stdio=contract["package"] + ".server:main",
                stdio_env={
                    "AIRCALL_API_ID": "synthetic-id",
                    "AIRCALL_API_TOKEN": "synthetic-token",
                    "AIRCALL_MCP_USE_KEYRING": "0",
                },
            )
            assert not offline_aircall.mutations

    return factory
