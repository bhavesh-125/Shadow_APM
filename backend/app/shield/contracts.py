import json
from dataclasses import dataclass, fields
from enum import Enum
from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from backend.app.shield.policy import Policy, Rule

LIMIT = 64 * 1024
DEPTH = 8
NODES = 128
WIDTH = 32


class Marker(Enum):
    REPLACE = "replace"


@dataclass(frozen=True, slots=True, repr=False)
class Object:
    fields: tuple[tuple[str, object], ...]


@dataclass(frozen=True, slots=True, repr=False)
class Route:
    api_id: int
    environment: str
    method: str
    template: str
    revision: int


@dataclass(frozen=True, slots=True, repr=False)
class Metadata:
    route: Route
    correlation: UUID
    media: str | None
    query: Object


@dataclass(frozen=True, slots=True, repr=False, weakref_slot=True)
class Candidate:
    metadata: Metadata
    body: Object | None


@dataclass(frozen=True, slots=True, repr=False)
class Sanitized:
    metadata: Metadata
    body: Object | None


class Reject(Enum):
    SOURCE = "unsafe_input"
    CANDIDATE = "invalid_candidate"
    SANITIZER = "sanitizer_failure"
    OUTPUT = "invalid_output"


def _encode(value: object):
    if type(value) is UUID:
        return str(value)
    if value is Marker.REPLACE:
        return {"marker": "replace"}
    if type(value) is Object:
        return dict(value.fields)
    if type(value) in (Candidate, Sanitized, Metadata, Route):
        return {field.name: getattr(value, field.name) for field in fields(value)}
    raise ValueError()


_ESCAPES = bytes.maketrans(bytes(range(32)) + b'"\\', bytes(34))


def _json_size(value: object) -> int:
    """Compact UTF-8 length on bounded, schema-checked values."""
    if type(value) is Object:
        pairs = value.fields
        return 2 + max(0, len(pairs) - 1) + sum(
            _json_size(key) + 1 + _json_size(item) for key, item in pairs
        )
    if type(value) is tuple:
        return 2 + max(0, len(value) - 1) + sum(_json_size(item) for item in value)
    if type(value) is str:
        raw = value.encode("utf-8")
        # Quotes, backslashes and ASCII controls require JSON escaping.
        if 0 not in raw.translate(_ESCAPES):
            return len(raw) + 2
    return len(json.dumps(value, default=_encode, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8"))


def fits(envelope: Candidate | Sanitized) -> bool:
    framing = len(b'{"metadata":,"body":}')
    return framing + _json_size(envelope.metadata) + _json_size(envelope.body) <= LIMIT


def _check(condition: bool) -> None:
    if not condition:
        raise ValueError()


def _same(value: object, expected: object) -> bool:
    # Python equality alone would admit booleans in place of integers.
    return type(value) is type(expected) and value == expected


def check_metadata(policy: "Policy", meta: Metadata) -> None:
    _check(type(meta) is Metadata and type(meta.route) is Route)
    if meta.route is not policy.route:
        for field in fields(Route):
            _check(_same(getattr(meta.route, field.name), getattr(policy.route, field.name)))
    _check(type(meta.correlation) is UUID and meta.correlation.version == 4)
    _check(_same(meta.media, "application/json" if policy.route.method == "POST" else None))
    _check(type(meta.query) is Object and type(meta.query.fields) is tuple)
    if meta.query.fields:
        _check(len(meta.query.fields) == 1 and policy.query_action in ("presence", "one"))
        pair = meta.query.fields[0]
        _check(type(pair) is tuple and len(pair) == 2 and _same(pair[0], policy.query_key))
        _check(_same(pair[1], True if policy.query_action == "presence" else 1))


def _validate_tree(rule: "Rule", root: Object, output: bool) -> None:
    # Independent iterative schema check. Never serialize an unchecked subtree.
    pending = [(rule, root, 1)]
    visited = 0
    while pending:
        current, value, depth = pending.pop()
        visited += 1
        _check(visited <= NODES and depth <= DEPTH)
        if current.action == "object":
            _check(type(value) is Object and type(value.fields) is tuple)
            expected = current.projected
            _check(len(value.fields) == len(expected) <= WIDTH)
            # Exact tuple identity proves all keys and typed scalar values. Other
            # tuples, including reconstructed inputs, still get field-by-field checks.
            if value.fields is (current.replacements if output else current.constants):
                visited += len(expected)
                _check(visited <= NODES and (not expected or depth < DEPTH))
                continue
            for pair, (key, child) in zip(value.fields, expected):
                _check(type(pair) is tuple and len(pair) == 2 and _same(pair[0], key))
                pending.append((child, pair[1], depth + 1))
        elif current.action == "array":
            _check(type(value) is tuple and len(value) <= WIDTH)
            pending.extend((current.item, item, depth + 1) for item in value)
        elif current.action == "replace":
            _check(_same(value, current.synthetic if output else Marker.REPLACE))
        else:
            _check(current.action == "allow" and any(_same(value, v) for v in current.values))


def _validate(policy: "Policy", envelope: Candidate | Sanitized, output: bool) -> None:
    check_metadata(policy, envelope.metadata)
    if policy.body is None:
        _check(envelope.body is None)
    else:
        _validate_tree(policy.body, envelope.body, output)
    # Schema checks above establish every byte except the fixed-width UUID for
    # these policies. Variable arrays and enumerations require actual encoding.
    if policy.fixed_sizes is None:
        _check(fits(envelope))
    else:
        _check(policy.fixed_sizes[int(output)] <= LIMIT)


def validate_candidate(policy: "Policy", candidate: Candidate) -> Candidate | Reject:
    try:
        _check(type(candidate) is Candidate)
        _validate(policy, candidate, False)
        return candidate
    except Exception:
        return Reject.CANDIDATE


def validate_output(policy: "Policy", output: Sanitized) -> Sanitized | Reject:
    try:
        _check(type(output) is Sanitized)
        _validate(policy, output, True)
        return output
    except Exception:
        return Reject.OUTPUT
