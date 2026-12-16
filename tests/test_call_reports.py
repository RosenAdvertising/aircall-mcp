"""Replay the call prompts through MCP and check the actual Aircall query parameters."""

import json

from mcp import Client
from mcp.types import TextContent, TextResourceContents
import pytest

from aircall_mcp import server
from aircall_mcp.reports import read_call_report

START = 1704067200
END = 1704153599


def call(identifier, duration, direction="inbound", **fields):
    return {"id": identifier, "direction": direction, "duration": duration, **fields}


@pytest.mark.asyncio
async def test_missed_inbound_and_team_totals_across_pages(offline_aircall):
    vendor = offline_aircall
    answered = call(1, 60, answered_at=START + 10)
    vendor.pages["calls", 1] = vendor.response(
        200,
        {
            "calls": [
                answered,
                call(2, 30, "outbound", missed_call_reason="no_answer"),
                call(3, 0, missed_call_reason="no_available_agent"),
                call(4, None),
            ]
        },
    )
    vendor.pages["calls", 2] = vendor.response(
        200,
        {
            "calls": [
                answered,
                call(5, 10, voicemail="synthetic recording"),
                call(6, 20, answered_at=START + 15, voicemail="previous recording"),
            ]
        },
    )
    vendor.pages["calls", 1, 9] = vendor.response(
        200, {"calls": [call(7, 60, "outbound"), call(8, 30, answered_at=START + 20)]}
    )
    async with Client(server.mcp, cache=None) as client:
        report = await read_call_report(
            client, number_ids=[8, 9], from_ts=START, to_ts=END, limit=4
        )
    assert vendor.reads == [
        (
            "calls",
            {
                "page": page,
                "per_page": 4,
                "number_id": number,
                "from": START,
                "to": END,
            },
        )
        for number, page in [(8, 1), (8, 2), (9, 1)]
    ]
    assert vendor.mutations == []
    assert report["coverage"] == "complete"
    assert report["records_read"] == 9
    assert report["numbers"][8]["calls"] == 6
    assert report["numbers"][8]["missed_rate"] == 2 / 5
    assert report["numbers"][9]["missed_rate"] == 0
    assert report["team"] == {
        "calls": 8,
        "inbound": 6,
        "answered_inbound": 3,
        "missed": 2,
        "missed_ids": [3, 5],
        "unknown_inbound": 1,
        "missed_rate": 2 / 6,
        "duration_seconds": 210,
        "average_seconds": 30,
    }


@pytest.mark.asyncio
async def test_later_miss_in_201_calls_and_explicit_last_page(offline_aircall):
    vendor = offline_aircall
    vendor.pages["calls", 1] = vendor.response(
        200,
        {
            "calls": [call(i, 1, answered_at=START + i) for i in range(1, 201)],
            "meta": {"total": 201, "next_page_link": "opaque continuation"},
        },
    )
    vendor.pages["calls", 2] = vendor.response(
        200,
        {
            "calls": [call(201, 0, missed_call_reason="outside_business_hours")],
            "meta": {"total": 201, "next_page_link": None},
        },
    )
    async with Client(server.mcp, cache=None) as client:
        report = await read_call_report(
            client, number_ids=[8], from_ts=START, to_ts=END, limit=200
        )
    assert report["records_read"] == 201
    assert report["coverage"] == "complete"
    assert report["team"]["missed_ids"] == [201]
    assert report["team"]["answered_inbound"] == 200
    assert report["team"]["average_seconds"] == 200 / 201
    assert vendor.reads == [
        (
            "calls",
            {"page": page, "per_page": 200, "number_id": 8, "from": START, "to": END},
        )
        for page in (1, 2)
    ]
    assert not vendor.mutations


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [429, 500, 200])
async def test_interrupted_or_repeating_page_is_partial(offline_aircall, status):
    vendor = offline_aircall
    body = {"calls": [call(1, None, "outbound")], "meta": {"next_page_link": "more"}}
    vendor.pages["calls", 1] = vendor.response(200, body)
    vendor.pages["calls", 2] = vendor.response(status, body)
    async with Client(server.mcp, cache=None) as client:
        report = await read_call_report(
            client, number_ids=[8], from_ts=START, to_ts=END
        )
    assert len(vendor.reads) == 2
    assert not vendor.mutations
    assert report["coverage"] == "partial"
    assert report["incomplete"] == [{"number_id": 8, "page": 2}]
    assert report["team"]["calls"] == 1
    assert report["team"]["missed_rate"] is None
    assert report["team"]["average_seconds"] is None


@pytest.mark.asyncio
async def test_each_paged_tool_includes_metadata_and_keeps_vendor_fields(
    offline_aircall,
):
    vendor = offline_aircall
    async with Client(server.mcp, cache=None) as client:
        for key in ("calls", "numbers", "contacts", "users", "teams"):
            meta = {"total": 6, "count": 2, "current_page": 2}
            vendor.pages[key, 2] = vendor.response(
                200, {key: [{"id": 1}, {"id": 2}], "meta": meta}
            )
            result = await client.call_tool("list_" + key, {"page": 2, "limit": 2})
            assert not result.is_error
            assert isinstance(result.content[0], TextContent)
            assert json.loads(result.content[0].text)["meta"] == {
                **meta,
                "returned": 2,
                "requested_limit": 2,
                "has_more": True,
                "next_page": 3,
            }
    assert not vendor.mutations


@pytest.mark.asyncio
async def test_live_resources_cap_results_and_never_write(offline_aircall):
    vendor = offline_aircall
    async with Client(server.mcp, cache=None) as client:
        for key, limit in (("numbers", 100), ("tags", 200)):
            vendor.pages[key, 1] = vendor.response(
                200, {key: [{"id": i} for i in range(201)]}
            )
            result = await client.read_resource("aircall://" + key)
            assert isinstance(result.contents[0], TextResourceContents)
            data = json.loads(result.contents[0].text)
            assert len(data[key]) == data["meta"]["returned"] == limit
            assert data["meta"]["truncated"] is True
            if key == "tags":
                assert "next_page" not in data["meta"]
    assert vendor.reads == [("numbers", {"page": 1, "per_page": 100}), ("tags", None)]
    assert not vendor.mutations
