import json
from dataclasses import asdict, replace
from uuid import uuid4

import pytest

from backend.app.shield import contracts, sanitizer
from backend.app.config import LocalProfile
from backend.app.shield.policy import configure
from backend.app.shield.contracts import (
    Candidate, Marker, Object, Reject, Sanitized, validate_candidate, validate_output,
)
from backend.app.shield.projection import project_metadata
from backend.app.shield.sanitizer import project, sanitize
from backend.tests.test_shield_json import INTEGER, REMOVE, metadata, source
from backend.tests.test_shield_policy import config, policy, spec
from backend.tests.test_shield_projection import catalog, project as catalog_meta


def test_fixed_get_envelope_limits_and_binding(monkeypatch):
    active, = configure(config(json.dumps([spec(template="/movies/{movie_id}")]))).policies
    meta = project_metadata(active, active.route, active.origin, uuid4(), "/movies/7", ())
    candidate = Candidate(meta, None)
    output = sanitize(active, candidate)
    assert type(output) is Sanitized and catalog().fixed_sizes is None
    for i, (item, gate, rejected) in enumerate([
        (candidate, validate_candidate, Reject.CANDIDATE),
        (output, validate_output, Reject.OUTPUT),
    ]):
        length = len(json.dumps(item, default=contracts._encode, ensure_ascii=False,
                                separators=(",", ":")).encode())
        assert active.fixed_sizes[i] == length
        monkeypatch.setattr(contracts, "LIMIT", length)
        assert gate(active, item) is item
        for bad in (replace(meta, query=Object((("page", 1),))),
                    replace(meta, media="application/json"),
                    replace(meta, route=replace(meta.route, revision=2)),
                    replace(meta, correlation=str(meta.correlation))):
            assert gate(active, replace(item, metadata=bad)) is rejected
        assert gate(active, replace(item, body=Object(()))) is rejected
        monkeypatch.setattr(contracts, "LIMIT", length - 1)
        assert gate(active, item) is rejected


def test_invalid_activation_and_sensitive_query():
    valid = json.dumps([spec()])
    assert configure(config(valid, "1")).reason == "invalid_activation"
    assert configure(config(valid, "false")).reason == "disabled"
    profile = LocalProfile(api_id=8, port=9202, base_path="/catalog",
                           routes=("/catalog/items",), query_key="api_key")
    raw = json.dumps([spec(api_id=8, template="/catalog/items", query="presence")])
    assert configure(config(raw, proxy_profiles=(profile,))).reason == "invalid_policy"


@pytest.fixture
def example():
    active = policy({"id": INTEGER, "token": REMOVE})
    return active, source(active, {"id": 872126, "token": "fixture-token"})


@pytest.mark.parametrize("body", [
    None, {}, Object(()), Object((("id", 1),)), Object((("id", "private"),)),
    Object((("id", Marker.REPLACE), ("id", Marker.REPLACE))),
    Object((("id", Marker.REPLACE), ("extra", None))), Object([("id", Marker.REPLACE)]),
    Object((("id", Marker.REPLACE), ("token", "hidden"))),
])
def test_corrupt_candidate(example, body):
    active, candidate = example
    bad = replace(candidate, body=body)
    assert validate_candidate(active, bad) is Reject.CANDIDATE
    assert sanitize(active, bad) is Reject.CANDIDATE


@pytest.mark.parametrize("value", [Marker.REPLACE, "replace", True, 1.0, 2, None, ("x",)])
def test_output_value(example, value):
    active, candidate = example
    bad = Sanitized(candidate.metadata, Object((("id", value),)))
    assert validate_output(active, bad) is Reject.OUTPUT


def test_output_shape_and_binding(example):
    active, candidate = example
    valid = sanitize(active, candidate)
    assert validate_output(active, valid) is valid
    assert validate_output(active, candidate) is Reject.OUTPUT
    assert validate_candidate(active, valid) is Reject.CANDIDATE
    for extra in ("token", "unknown"):
        bad = Object(valid.body.fields + ((extra, "opaque"),))
        assert validate_output(active, replace(valid, body=bad)) is Reject.OUTPUT
    meta = valid.metadata
    for change in [dict(route=replace(meta.route, revision=True)), dict(media="text/plain"),
                   dict(correlation="raw"), dict(query=Object((("private", True),)))]:
        modified = replace(meta, **change)
        assert validate_output(active, replace(valid, metadata=modified)) is Reject.OUTPUT
        assert project(active, modified, b'{"id":1,"token":null}') is Reject.SOURCE


def test_get_query_contract():
    active = catalog()
    valid = project(active, catalog_meta(active))
    assert isinstance(sanitize(active, valid), Sanitized)
    meta = replace(valid.metadata, query=Object((("page", 1),)))
    assert validate_candidate(active, Candidate(meta, None)) is Reject.CANDIDATE
    assert validate_output(active, Sanitized(meta, None)) is Reject.OUTPUT


def test_independent_size_checks(example, monkeypatch):
    active, candidate = example
    valid = sanitize(active, candidate)
    monkeypatch.setattr(contracts, "LIMIT", 1)
    assert validate_candidate(active, candidate) is Reject.CANDIDATE
    assert validate_output(active, valid) is Reject.OUTPUT


def test_corrupt_array_structure():
    active = policy({"items": {"array": INTEGER}})
    for values in [(Marker.REPLACE,) * 33, (None,), [Marker.REPLACE]]:
        candidate = Candidate(metadata(active), Object((("items", values),)))
        assert validate_candidate(active, candidate) is Reject.CANDIDATE


@pytest.mark.parametrize("stage,expected", [
    ("_project", Reject.SOURCE), ("_render", Reject.SANITIZER),
    ("validate_output", Reject.SANITIZER), ("validate_candidate", Reject.SOURCE),
])
def test_injected_failures(example, monkeypatch, caplog, capsys, stage, expected):
    active, candidate = example

    def fail(*args):
        raise RuntimeError("exception-canary")

    monkeypatch.setattr(sanitizer, stage, fail)
    if stage in ("_project", "validate_candidate"):
        result = source(active, {"id": 9, "token": "input-canary"})
    else:
        result = sanitize(active, candidate)
    assert result is expected
    streams = capsys.readouterr()
    for marker in ("exception-canary", "input-canary"):
        assert marker not in repr(result) + caplog.text + streams.out + streams.err


def test_corrupt_render_has_no_partial_result(example, monkeypatch):
    active, candidate = example
    monkeypatch.setattr(sanitizer, "_render", lambda *args: Object((("id", "invalid"),)))
    assert sanitize(active, candidate) is Reject.OUTPUT


def test_distinct_surfaces(caplog, capsys):
    active = policy({"email": {"replace": "email"}, "id": INTEGER, "token": REMOVE})
    headers = (("Authorization", "header-canary"), ("Cookie", "cookie-canary"),
               ("Host", "host-canary"), ("Baggage", "trace-canary"))
    meta = project_metadata(active, active.route, active.origin, uuid4(), "/bookings", headers)
    raw = json.dumps(dict(email="email-canary", id=97251827, token="secret-canary")).encode()
    candidate = project(active, meta, raw)
    output = sanitize(active, candidate)
    assert isinstance(output, Sanitized)
    assert dict(output.body.fields) == {"email": "user@example.invalid", "id": 1}
    assert candidate.body.fields == (("email", Marker.REPLACE), ("id", Marker.REPLACE))
    assert "email" not in repr(candidate) + repr(output) + repr(candidate.body)
    streams = capsys.readouterr()
    sinks = str(asdict(candidate)) + str(asdict(output)) + repr(meta) + caplog.text
    for marker in [value for _, value in headers] + ["email-canary", "secret-canary", "97251827"]:
        assert marker not in sinks + streams.out + streams.err


@pytest.mark.parametrize("dynamic", [True, False])
def test_compiled_and_variable_sizes(monkeypatch, dynamic):
    fields = {"customer": {"object": {"é": INTEGER, "token": REMOVE}}}
    data = {"customer": {"é": 23, "token": None}}
    if dynamic:
        fields["values"] = {"array": {"replace": "boolean"}}
        data["values"] = [True, False]
    active = policy(fields)
    candidate = source(active, data)
    output = sanitize(active, candidate)
    assert (active.fixed_sizes is None) == dynamic
    for index, (value, gate, rejection) in enumerate([
        (candidate, validate_candidate, Reject.CANDIDATE),
        (output, validate_output, Reject.OUTPUT),
    ]):
        encoded = json.dumps(value, default=contracts._encode, ensure_ascii=False,
                             separators=(",", ":")).encode()
        if not dynamic:
            assert active.fixed_sizes[index] == len(encoded)
        monkeypatch.setattr(contracts, "LIMIT", len(encoded))
        assert contracts.fits(value) and gate(active, value) is value
        monkeypatch.setattr(contracts, "LIMIT", len(encoded) - 1)
        assert not contracts.fits(value) and gate(active, value) is rejection


def test_compiled_nested_fields_reject_reconstructed_corruption():
    active = policy({"group": {"object": {"id": INTEGER}}})
    candidate = source(active, {"group": {"id": 4}})
    output = sanitize(active, candidate)
    for item, gate, rejection in [(candidate, validate_candidate, Reject.CANDIDATE),
                                  (output, validate_output, Reject.OUTPUT)]:
        child = item.body.fields[0][1]
        rebuilt = Object((("group", Object(tuple(list(child.fields)))),))
        assert gate(active, replace(item, body=rebuilt)) is not rejection
        for key, value in [("id", True), ("id", "unexpected"), ("other", 1)]:
            changed = Object((("group", Object(((key, value),))),))
            assert gate(active, replace(item, body=changed)) is rejection


@pytest.mark.parametrize("text", ['\x00\x01\n\t"\\', "é🌍", "a" * 65536, "x" * 120 + "\r"])
def test_json_size_matches_encoder(text):
    value = Object((("key", (text, None, True, Marker.REPLACE, 1.0)),))
    expected = json.dumps(value, default=contracts._encode, ensure_ascii=False,
                          separators=(",", ":")).encode()
    assert contracts._json_size(value) == len(expected)
