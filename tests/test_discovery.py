"""Cross-check user-facing examples and package metadata with MCP discovery."""

import ast
import json
from pathlib import Path
import re
import shlex

from mcp import Client
from mcp.types import TextContent
import pytest

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

from aircall_mcp import __version__, server


ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
MANIFEST = json.loads((ROOT / "server.json").read_text(encoding="utf-8"))
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
    "project"
]


def table(section):
    block = README.split(f"<!-- {section}:start -->")[1].split(
        f"<!-- {section}:end -->"
    )[0]
    rows = re.findall(r"^\| `([^`]+)` +\| ([^|]+?) +\|", block, re.M)
    assert len(rows) == len(dict(rows))
    return dict(rows)


@pytest.mark.asyncio
async def test_readme_replays_first_read(offline_aircall):
    assert "utm_campaign=aircall-mcp" in README.splitlines()[0]
    example = re.search(r"```python\n(.*?)\n```.*?```json\n(.*?)\n```", README, re.S)
    assert example and len(README[: example.end()].split()) <= 150
    call = ast.parse(example[1], mode="eval").body
    assert isinstance(call, ast.Call) and not call.args
    assert isinstance(call.func, ast.Name)
    name = call.func.id
    assert name == "list_calls"
    arguments = {}
    for keyword in call.keywords:
        assert keyword.arg is not None and keyword.arg not in arguments
        arguments[keyword.arg] = ast.literal_eval(keyword.value)
    offline_aircall.pages["calls", 1] = offline_aircall.response(
        200,
        {
            "calls": [
                {
                    "id": 42,
                    "direction": "inbound",
                    "answered_at": None,
                    "missed_call_reason": "no_available_agent",
                }
            ]
        },
    )
    async with Client(server.mcp, cache=None) as client:
        result = await client.call_tool(name, arguments)
    assert not result.is_error
    assert isinstance(result.content[0], TextContent)
    assert json.loads(result.content[0].text) == json.loads(example[2])
    assert offline_aircall.reads == [
        ("calls", {"from": 1704067200, "to": 1704153599, "page": 1, "per_page": 2})
    ]
    assert not offline_aircall.mutations


@pytest.mark.asyncio
async def test_inventory_hints_and_input_descriptions():
    tools = {t.name: t for t in await server.mcp.list_tools()}
    effects = table("tools")
    assert tools.keys() == effects.keys() == server.TOOL_METADATA.keys()
    assert len(tools) == 22
    assert list(effects.values()).count("Read") == 14
    assert list(effects.values()).count("Write") == 7
    assert [n for n, effect in effects.items() if effect == "Delete"] == [
        "delete_contact"
    ]
    assert "22 tools** (14 read · 7 write · 1 delete · 0 unavailable)" in README
    for name, tool in tools.items():
        inputs = tool.input_schema["properties"]
        assert "confirm" not in inputs
        assert all(arg.get("description") for arg in inputs.values())
        assert tool.title and tool.description and tool.annotations
        read = effects[name] == "Read"
        overwrite = name in {"update_contact", "delete_contact"}
        outbound = name in {"initiate_call", "transfer_call"}
        assert tool.annotations.model_dump(by_alias=True, exclude_none=True) == {
            "readOnlyHint": read,
            "destructiveHint": overwrite or outbound,
            "idempotentHint": read or overwrite,
            "openWorldHint": True,
        }
    assert set(tools["list_calls"].input_schema["properties"]) == {
        "page",
        "limit",
        "number_id",
        "from_ts",
        "to_ts",
        "per_page",
    }
    assert set(tools["list_tags"].input_schema["properties"]) == {"limit"}
    capabilities = json.loads(await server.capabilities_resource())
    paging = capabilities["tools"]["list_tags"]["pagination"]
    assert paging == {
        "class": "PG-D",
        "parameters": {"limit": {"default": 25, "maximum": 200}},
    }
    prompts = table("prompts")
    assert {p.name for p in await server.mcp.list_prompts()} == prompts.keys()
    for prompt in await server.mcp.list_prompts():
        assert prompt.arguments is not None
        assert [a.name for a in prompt.arguments] == re.findall(
            r"`([^`]+)`", prompts[prompt.name]
        )
        assert all(a.description for a in prompt.arguments)
    formats = {"application/json": "JSON", "text/markdown": "Markdown"}
    resources = await server.mcp.list_resources()
    documented = table("resources")
    assert {str(r.uri) for r in resources} == documented.keys()
    for resource in resources:
        assert resource.mime_type is not None
        assert formats[resource.mime_type] == documented[str(resource.uri)]
    assert all(r.name and r.title and r.description for r in resources)


def test_release_metadata_and_client_commands():
    (package,) = MANIFEST["packages"]
    assert MANIFEST["name"] == "io.github.rosenadvertising/aircall-mcp"
    assert package["transport"] == {"type": "stdio"}
    assert package["identifier"] == PROJECT["name"] == server.mcp.name
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    (locked,) = [p for p in lock["package"] if p["name"] == PROJECT["name"]]
    assert {
        __version__,
        PROJECT["version"],
        server.mcp.version,
        locked["version"],
        MANIFEST["version"],
        package["version"],
    } == {"0.2.0"}

    variables = {item["name"]: item for item in package["environmentVariables"]}
    env = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert set(re.findall(r"^([A-Z_]+)=", env, re.M)) == variables.keys()
    install = README.split("## Install")[1].split("## Connect a client")[0]
    assert set(re.findall(r"^\| `([A-Z_]+)` +\|", install, re.M)) == variables.keys()
    for name in ("AIRCALL_API_ID", "AIRCALL_API_TOKEN"):
        assert variables[name]["isRequired"] and variables[name]["isSecret"]

    clients = README.split("## Connect a client")[1].split("## Verify")[0]
    desktop, cli, cursor, terminal = re.findall(r"```\w+\n(.*?)\n```", clients, re.S)
    config = json.loads(desktop)["mcpServers"]["aircall"]
    assert json.loads(cursor)["mcpServers"]["aircall"] == config
    assert tomllib.loads(terminal)["mcp_servers"]["aircall"] == config
    command = [config["command"], *config["args"]]
    assert shlex.split(cli) == [
        "claude",
        "mcp",
        "add",
        "--transport",
        "stdio",
        "aircall",
        "--",
        *command,
    ]
    assert command[:4] == ["uv", "run", "--locked", "--directory"]
    assert PROJECT["scripts"][command[-1]] == "aircall_mcp.server:main"
