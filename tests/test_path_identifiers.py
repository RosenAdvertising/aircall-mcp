"""Regression coverage for every ID-bearing client path call site.

The transport boundary is replaced, so rejected identifiers must fail before
any HTTP call, including a preliminary read in a merge/update operation.
"""

import inspect
from unittest.mock import Mock

import pytest
import requests

from aircall_mcp.client import AircallClient

CASES = [
    ("get_number", "number_id"),
    ("get_call", "call_id"),
    ("transfer_call", "call_id"),
    ("add_call_comment", "call_id"),
    ("tag_call", "call_id"),
    ("get_call_transcript", "call_id"),
    ("get_call_summary", "call_id"),
    ("get_contact", "contact_id"),
    ("update_contact", "contact_id"),
    ("delete_contact", "contact_id"),
    ("get_user", "user_id"),
    ("get_team", "team_id"),
]


def client_and_arguments(method, monkeypatch):
    client = object.__new__(AircallClient)
    response = requests.Response()
    response.status_code = 200
    response._content = b'{"id": "normal-id", "success": true}'
    client.session = requests.Session()
    request = Mock(return_value=response)
    monkeypatch.setattr(client.session, "request", request)
    kwargs = {}
    for key, param in inspect.signature(getattr(client, method)).parameters.items():
        if param.default is not inspect.Parameter.empty or param.kind in (
            inspect.Parameter.VAR_KEYWORD,
            inspect.Parameter.VAR_POSITIONAL,
        ):
            continue
        annotation = str(param.annotation)
        if "dict" in annotation or key in {"body", "fields", "overlay"}:
            kwargs[key] = {"name": "probe"}
        elif "int" in annotation:
            kwargs[key] = 1
        else:
            kwargs[key] = "normal-id"
    if "resource" in kwargs:
        kwargs["resource"] = "matters"
    if "path" in kwargs:
        kwargs["path"] = "/tasks"
    if method == "tag_call":
        kwargs["tag_ids"] = [1]
    if method == "update_contact" and AircallClient.__name__ == "CloudTalkClient":
        kwargs["name"] = "probe"
    if method == "update_contact":
        kwargs["first_name"] = "probe"
    return client, kwargs, request


@pytest.mark.parametrize(("method", "parameter"), CASES)
@pytest.mark.parametrize(
    "value",
    ["", ".", "..", "a/../b", "%2e%2e", "a?b", "a#b", "a\\b", " ", "a\n", None, True],
)
def test_invalid_path_id_never_reaches_transport(method, parameter, value, monkeypatch):
    client, kwargs, request = client_and_arguments(method, monkeypatch)
    kwargs[parameter] = value
    with pytest.raises(Exception) as caught:
        getattr(client, method)(**kwargs)
    error = caught.value
    assert parameter in str(error) or getattr(error, "field", None) == parameter
    assert "identifier" in str(error) or "identifier" in getattr(error, "expected", "")
    request.assert_not_called()


@pytest.mark.parametrize(("method", "parameter"), CASES)
@pytest.mark.parametrize(
    "value", ["normal-id", "550e8400-e29b-41d4-a716-446655440000", "123", 123]
)
def test_normal_path_id_reaches_transport(method, parameter, value, monkeypatch):
    client, kwargs, request = client_and_arguments(method, monkeypatch)
    kwargs[parameter] = value
    getattr(client, method)(**kwargs)
    assert request.called
    assert any(str(value) in call.args[1].split("/") for call in request.call_args_list)
