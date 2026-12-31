import json
import math
from dataclasses import dataclass

from backend.app.shield.contracts import (
    DEPTH, LIMIT, NODES, WIDTH, Candidate, Marker, Metadata, Object, Reject, Sanitized,
    check_metadata, validate_candidate, validate_output,
)
from backend.app.shield.policy import Policy, Rule, require, unique


@dataclass
class Budget:
    remaining: int = NODES

    def visit(self, depth: int) -> None:
        self.remaining -= 1
        require(self.remaining >= 0 and depth <= DEPTH)


_TYPES = {
    "integer": (int,), "number": (int, float), "boolean": (bool,),
    "text": (str,), "email": (str,), "null": (type(None),),
}


def _replacement(kind: str, value: object) -> Marker:
    require(type(value) in _TYPES[kind])
    if type(value) is int:
        require(-(2 ** 63) <= value < 2 ** 63)
    if type(value) is str:
        value.encode("utf-8")
    return Marker.REPLACE


def _project(rule: Rule, value: object, budget: Budget, depth: int) -> object:
    budget.visit(depth)
    if rule.action == "object":
        require(type(value) is dict and len(value) <= WIDTH)
        # Exact membership inherits the compiled key byte and normalization checks.
        require(value.keys() == rule.names)
        if rule.constants is not None:
            budget.remaining -= len(rule.fields)
            require(budget.remaining >= 0 and (not rule.fields or depth < DEPTH))
            for name, child in rule.projected:
                _replacement(child.values[0], value[name])
            return Object(rule.constants)
        fields = []
        for name, child in rule.fields:
            if child.action == "remove":
                budget.visit(depth + 1)
                continue
            fields.append((name, _project(child, value[name], budget, depth + 1)))
        return Object(tuple(fields))
    if rule.action == "array":
        require(type(value) is list and len(value) <= WIDTH)
        return tuple(_project(rule.item, item, budget, depth + 1) for item in value)
    if rule.action == "replace":
        return _replacement(rule.values[0], value)
    require(rule.action == "allow")
    return next(item for item in rule.values if type(item) is type(value) and item == value)


def _finite(text: str) -> float:
    value = float(text)
    require(math.isfinite(value))
    return value


def project(policy: Policy, metadata: Metadata, body: bytes = b"") -> Candidate | Reject:
    """Offline adapter for complete JSON bytes. Only the bounded projection survives."""
    try:
        require(type(body) is bytes and len(body) <= LIMIT)
        decoded = None
        if body:
            decoded = json.loads(body.decode("utf-8"), object_pairs_hook=unique,
                                 parse_float=_finite, parse_constant=_finite)
            require(type(decoded) is dict)
        return project_validated(policy, metadata, decoded, len(body))
    except Exception:
        return Reject.SOURCE


def project_validated(
    policy: Policy, metadata: Metadata, decoded: dict | None, size: int,
) -> Candidate | Reject:
    """Reuse the complete, duplicate-checked Stage 3 parse without retaining it."""
    try:
        check_metadata(policy, metadata)
        projected = None
        if policy.body is None:
            require(size == 0 and decoded is None)
        else:
            require(0 < size <= LIMIT and type(decoded) is dict)
            projected = _project(policy.body, decoded, Budget(), 1)
        return validate_candidate(policy, Candidate(metadata, projected))
    except Exception:
        return Reject.SOURCE


def _render(rule: Rule, value: object) -> object:
    if rule.action == "object":
        if rule.replacements is not None:
            return Object(rule.replacements)
        fields = dict(value.fields)
        return Object(tuple(
            (key, _render(child, fields[key]))
            for key, child in rule.projected
        ))
    if rule.action == "array":
        return tuple(_render(rule.item, item) for item in value)
    if rule.action == "replace":
        require(value is Marker.REPLACE)
        return rule.synthetic
    return value


def sanitize(policy: Policy, candidate: Candidate) -> Sanitized | Reject:
    try:
        if validate_candidate(policy, candidate) is Reject.CANDIDATE:
            return Reject.CANDIDATE
        body = _render(policy.body, candidate.body) if policy.body else None
        return validate_output(policy, Sanitized(candidate.metadata, body))
    except Exception:
        return Reject.SANITIZER
