"""Check the guidance returned by the in-memory MCP server without vendor calls."""

import ast
import asyncio
import re
import unittest

from mcp import Client

from aircall_mcp import server


async def _guidance():
    async with Client(server.mcp, cache=None) as client:
        tools = {t.name: t.input_schema for t in (await client.list_tools()).tools}
        prompts = {}
        for prompt in (await client.list_prompts()).prompts:
            args = {a.name: "42" for a in prompt.arguments or []}
            result = await client.get_prompt(prompt.name, arguments=args)
            body = "\n".join(m.content.text for m in result.messages)
            prompts[prompt.name] = (prompt.description or "") + "\n" + body
        notes = await client.read_resource("aircall://security-notes")
        return tools, prompts, notes.contents[0].text


class TestPromptRegistry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools, cls.prompts, cls.notes = asyncio.run(_guidance())

    def test_every_call_matches_its_registered_schema(self):
        self.assertEqual(len(self.prompts), 3)
        for name, text in self.prompts.items():
            with self.subTest(prompt=name):
                # Keep calls in inline code so a new bare tool or argument cannot slip by.
                examples = re.findall(r"`([^`]+)`", text)
                self.assertTrue(examples)
                prose = re.sub(r"`[^`]+`", "", text)
                self.assertNotRegex(prose, r"\b\w+_\w+\b|\w+\s*=")
                for example in examples:
                    call = ast.parse(example, mode="eval").body
                    self.assertIsInstance(call, ast.Call)
                    self.assertIsInstance(call.func, ast.Name)
                    self.assertFalse(call.args, example)
                    self.assertIn(call.func.id, self.tools)
                    schema = self.tools[call.func.id]
                    keys = {kw.arg for kw in call.keywords}
                    self.assertEqual(len(keys), len(call.keywords), example)
                    self.assertLessEqual(keys, set(schema.get("properties", {})), example)
                    self.assertLessEqual(set(schema.get("required", [])), keys, example)

    def test_missed_calls_are_filtered_after_paging_over_fixed_bounds(self):
        text = self.prompts["missed_call_follow_up"]
        self.assertIn("list_calls(from_ts=start, to_ts=end, page=1, limit=25)", text)
        self.assertIn("Keep both bounds fixed", text)
        self.assertLess(
            text.index("increment the page"), text.index("Filter the returned calls locally")
        )
        self.assertIn("missed inbound calls", text)
        self.assertIn("partial coverage", text)
        self.assertNotRegex(text.lower(), r"status\s*(?:=|filter)")

    def test_team_totals_are_computed_from_the_calls(self):
        text = self.prompts["team_call_report"]
        self.assertIn("list_calls(number_id=number, from_ts=start, to_ts=end", text)
        self.assertIn("Aggregate locally", text)

    def test_resource_classifies_each_registered_tool_once(self):
        section = self.notes.split("## Tool classification")[1].split("##")[0]
        self.assertCountEqual(re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", section), self.tools)
