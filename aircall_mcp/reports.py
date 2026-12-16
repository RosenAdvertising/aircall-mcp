"""Read-only client workflow for a team with known Aircall number IDs."""

from collections import defaultdict
from collections.abc import Iterable
import json

from mcp import Client
from mcp.shared.exceptions import MCPError
from mcp_types import TextContent

from aircall_mcp.client import DEFAULT_LIMIT, MAX_LIMIT


def _totals(calls: list[dict]) -> dict:
    inbound = [call for call in calls if call.get("direction") == "inbound"]
    answered = sum(call.get("answered_at") is not None for call in inbound)
    missed = [
        call["id"]
        for call in inbound
        if call.get("answered_at") is None
        and (call.get("missed_call_reason") or call.get("voicemail"))
    ]
    durations = [
        call["duration"]
        for call in calls
        if type(call.get("duration")) in (int, float) and call["duration"] >= 0
    ]
    seconds = sum(durations)
    return {
        "calls": len(calls),
        "inbound": len(inbound),
        "answered_inbound": answered,
        "missed": len(missed),
        "missed_ids": missed,
        "unknown_inbound": len(inbound) - answered - len(missed),
        "missed_rate": len(missed) / len(inbound) if inbound else None,
        "duration_seconds": seconds,
        "average_seconds": seconds / len(durations) if durations else None,
    }


async def read_call_report(
    client: Client,
    *,
    number_ids: Iterable[int],
    from_ts: int,
    to_ts: int,
    limit: int = DEFAULT_LIMIT,
) -> dict:
    """Collect a fixed window for the supplied team numbers with an open MCP client."""
    if (
        any(type(n) is not int for n in (from_ts, to_ts, limit))
        or not 0 < from_ts <= to_ts
        or not 1 <= limit <= MAX_LIMIT
    ):
        raise ValueError("Supply ordered positive Unix seconds and a valid page size.")
    numbers = dict.fromkeys(number_ids)
    if not numbers or any(type(n) is not int or n <= 0 for n in numbers):
        raise ValueError("Supply at least one positive Aircall number ID.")

    calls = {}
    by_number = defaultdict(dict)
    records_read = 0
    incomplete = {}
    for number in numbers:
        page = 1
        filters = dict(number_id=number, from_ts=from_ts, to_ts=to_ts, limit=limit)
        while True:
            location = {"number_id": number, "page": page}
            try:
                result = await client.call_tool("list_calls", {**filters, "page": page})
            except (MCPError, TimeoutError):
                incomplete[number, page] = location
                break
            if (
                result.is_error
                or not result.content
                or not isinstance(result.content[0], TextContent)
            ):
                incomplete[number, page] = location
                break
            data = json.loads(result.content[0].text)
            rows, meta = data["calls"], data["meta"]
            records_read += len(rows)
            previous = len(by_number[number])
            for row in rows:
                call_id = row.get("id")
                if type(call_id) is not int or call_id <= 0:
                    incomplete[number, page] = location
                    continue
                by_number[number][call_id] = calls[call_id] = row
            if meta.get("truncated"):
                incomplete[number, page] = location
            if meta["has_more"] is False:
                break
            if len(by_number[number]) == previous:
                # A repeated or empty page with a continuation cannot prove coverage.
                incomplete[number, page] = location
                break
            page += 1

    return {
        "coverage": "partial" if incomplete else "complete",
        "incomplete": list(incomplete.values()),
        "records_read": records_read,
        "numbers": {n: _totals(list(by_number[n].values())) for n in numbers},
        "team": _totals(list(calls.values())),
    }
