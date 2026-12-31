import json
from dataclasses import asdict
from uuid import uuid4

import pytest

from backend.app.shield.contracts import (
    LIMIT, Candidate, Marker, Object, Reject, Sanitized, fits,
)
from backend.app.shield.policy import configure
from backend.app.shield.projection import project_metadata
from backend.app.shield.sanitizer import project, sanitize
from backend.tests.test_shield_policy import booking, config, policy


REMOVE = {"remove": True}
INTEGER = {"replace": "integer"}


def metadata(active):
    return project_metadata(active, active.route, active.origin, uuid4(), "/bookings", ())


def source(active, data):
    return project(active, metadata(active), json.dumps(data, ensure_ascii=False).encode())


def test_declared_removal():
    active = policy({"phone": REMOVE, "password": REMOVE, "email": {"replace": "email"}})
    outputs = []
    for private in ("first-private", "second-private"):
        raw = json.dumps(dict(phone=private, password={"nested": private}, email=private)).encode()
        before = bytes(bytearray(raw))
        candidate = project(active, metadata(active), raw)
        assert raw == before and candidate.body == Object((("email", Marker.REPLACE),))
        assert private not in str(asdict(candidate))
        outputs.append(sanitize(active, candidate).body)
    assert outputs[0] == outputs[1] == Object((("email", "user@example.invalid"),))


@pytest.mark.parametrize("name", ["extra", "secret", "credential", "user_id", "Token", "EMAIL"])
def test_undeclared_rejects_whole(name):
    active = policy({"customer": {"object": {"email": REMOVE}}})
    assert source(active, {"customer": {"email": "a", name: "b"}}) is Reject.SOURCE


@pytest.mark.parametrize("raw", [
    b"null", b"[]", b"{", b'{"x":1,"x":2}', b'{"x":1,"X":2}', b'{"X":1}',
    b'{"x":false}', b'{"x":1.0}', b'{"x":null}', b'{"x":NaN}', b'{"x":1e999}',
    b'{"x":9223372036854775808}', b'{"x":-9223372036854775809}', b"\xff",
    b'{"x":1,"\\u0078":2}', b'{"x":1,"\\uff58":2}', b'{"x":[]}', b'{"x":{}}',
])
def test_invalid_json_or_type(raw):
    active = policy({"x": INTEGER})
    assert project(active, metadata(active), raw) is Reject.SOURCE


def test_escaped_and_numeric_limits():
    active = policy({"x": INTEGER})
    for value in (-(2 ** 63), 2 ** 63 - 1):
        raw = b'{"\\u0078":' + str(value).encode() + b"}"
        result = sanitize(active, project(active, metadata(active), raw))
        assert result.body.fields == (("x", 1),)


def test_arrays_enum_and_types():
    active = policy({"items": {"array": {"object": {"status": {"allow": ["open"]},
                     "price": {"replace": "number"}, "reserved": {"replace": "boolean"},
                     "empty": {"replace": "null"}}}}})
    row = dict(status="open", price=42.5, reserved=True, empty=None)
    output = sanitize(active, source(active, {"items": [row]}))
    assert dict(output.body.fields[0][1][0].fields) == dict(row, price=1.0, reserved=False)
    for value in (dict(row, status="closed"), dict(row, reserved=1), dict(row, empty=False)):
        assert source(active, {"items": [value]}) is Reject.SOURCE


def test_body_multibyte_limit():
    active = policy({"x": REMOVE})
    raw = json.dumps({"x": "é"}, ensure_ascii=False).encode()
    exact = raw.ljust(LIMIT)
    assert isinstance(project(active, metadata(active), exact), Candidate)
    assert project(active, metadata(active), exact + b" ") is Reject.SOURCE


@pytest.mark.parametrize("kind", [Candidate, Sanitized])
def test_encoded_envelope_limit(kind):
    # Exercise the byte guard independently of the narrower synthetic vocabulary.
    meta = metadata(policy({}))
    def sized(n):
        return kind(meta, Object((("x", "é" + "a" * n),)))
    low, high = 0, LIMIT
    while high - low > 1:
        mid = (low + high) // 2
        if fits(sized(mid)):
            low = mid
        else:
            high = mid
    from backend.app.shield.contracts import _encode
    assert len(json.dumps(sized(low), default=_encode, ensure_ascii=False,
                          separators=(",", ":")).encode()) == LIMIT
    assert fits(sized(low)) and not fits(sized(low + 1))


def test_depth_fields_and_key_bytes():
    rule, data = INTEGER, 42
    for _ in range(7):
        rule, data = {"object": {"x": rule}}, {"x": data}
    assert isinstance(source(policy(rule["object"]), data), Candidate)
    for key in ("é" * 32, "a" * 64, "İ" * 21 + "a"):
        assert isinstance(source(policy({key: REMOVE}), {key: 1}), Candidate)
    fields = {"x" + str(i): REMOVE for i in range(32)}
    assert isinstance(source(policy(fields), dict.fromkeys(fields)), Candidate)
    for bad in [{"x": rule}, dict(fields, extra=REMOVE), {"é" * 32 + "a": REMOVE},
                {"İ" * 21 + "ab": REMOVE}, {"x": REMOVE, "Ｘ": REMOVE}, {"bad-name": REMOVE}]:
        assert not configure(config(json.dumps([booking(bad)]))).policies


def test_nodes_and_array_width():
    active = policy({key: {"array": INTEGER} for key in "abcd"})
    # Root plus four arrays and 123 array members.
    data = {key: [1] * size for key, size in zip("abcd", [32, 32, 32, 27])}
    assert isinstance(source(active, data), Candidate)
    data["d"].append(1)
    assert source(active, data) is Reject.SOURCE
    data["d"] = []
    data["a"].append(1)
    assert source(active, data) is Reject.SOURCE
