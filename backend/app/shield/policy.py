import json
import re
import unicodedata
from dataclasses import dataclass, field
from uuid import UUID

from backend.app.config import Settings
from backend.app.proxy.profiles import DEMO_POST_ROUTES, DEMO_ROUTES
from backend.app.shield.contracts import (
    DEPTH, LIMIT, NODES, WIDTH, Candidate, Marker, Metadata, Object, Route, Sanitized, _encode,
)


@dataclass(frozen=True, slots=True, repr=False)
class Rule:
    action: str
    fields: tuple[tuple[str, "Rule"], ...] = ()
    item: "Rule | None" = None
    values: tuple = ()
    names: frozenset[str] = field(init=False)
    projected: tuple = field(init=False)
    constants: tuple | None = field(init=False)
    replacements: tuple | None = field(init=False)

    def __post_init__(self):
        projected = tuple((k, r) for k, r in self.fields if r.action != "remove")
        object.__setattr__(self, "names", frozenset(k for k, _ in self.fields))
        object.__setattr__(self, "projected", projected)
        # Only flat tuples of immutable policy literals can be shared across requests.
        fixed = self.action == "object" and all(r.action == "replace" for _, r in projected)
        markers = tuple((k, Marker.REPLACE) for k, _ in projected) if fixed else None
        values = tuple((k, r.synthetic) for k, r in projected) if fixed else None
        object.__setattr__(self, "constants", markers)
        object.__setattr__(self, "replacements", values)

    @property
    def synthetic(self):
        return {
            "email": "user@example.invalid", "text": "sample", "integer": 1,
            "number": 1.0, "boolean": False, "null": None,
        }[self.values[0]]


@dataclass(frozen=True, slots=True, repr=False)
class Policy:
    route: Route
    origin: str
    query_key: str | None
    query_max: int
    query_action: str
    body: Rule | None
    fixed_sizes: tuple[int, int] | None = field(init=False, default=None)

    def __post_init__(self):
        # A validated UUID has fixed width. Only compile shapes whose query,
        # media and body are determined completely by this binding.
        if self.query_key is not None:
            return
        if self.route.method == "GET" and self.body is None and self.query_action == "remove":
            shapes = (None, None)
            media = None
        elif self.route.method == "POST" and self.body is not None:
            shapes = _fixed_shapes(self.body)
            if shapes is None:
                return
            media = "application/json"
        else:
            return
        meta = Metadata(self.route, UUID(int=0, version=4), media, Object(()))
        envelopes = Candidate(meta, shapes[0]), Sanitized(meta, shapes[1])
        sizes = tuple(len(json.dumps(item, default=_encode, ensure_ascii=False,
                                     separators=(",", ":")).encode()) for item in envelopes)
        object.__setattr__(self, "fixed_sizes", sizes)


def _fixed_shapes(rule: Rule) -> tuple[Object, Object] | None:
    if rule.action != "object":
        return None
    if rule.constants is not None:
        return Object(rule.constants), Object(rule.replacements)
    markers, replacements = [], []
    for key, child in rule.projected:
        shapes = _fixed_shapes(child)
        if shapes is None:
            return None
        markers.append((key, shapes[0]))
        replacements.append((key, shapes[1]))
    return Object(tuple(markers)), Object(tuple(replacements))


@dataclass(frozen=True, slots=True, repr=False)
class Configuration:
    reason: str
    policies: tuple[Policy, ...] = ()


def require(condition: bool) -> None:
    if not condition:
        raise ValueError()


def unique(pairs: list) -> dict:
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def normalized(key: str) -> str:
    require(type(key) is str and 0 < len(key.encode()) <= 64)
    folded = unicodedata.normalize("NFKC", key).casefold()
    require(len(folded.encode()) <= 64)
    return folded


def _mandatory_removal(folded: str) -> bool:
    return bool(re.search(
        "pass|pwd|token|secret|credential|apikey|cookie|session|card|cvv|pin|auth|"
        "privatekey|payment|accesskey|bearer|baggage|signature",
        folded.replace("_", ""),
    ))


def _rule(spec: dict, depth: int, budget: list[int]) -> Rule:
    budget[0] -= 1
    require(depth <= DEPTH and budget[0] >= 0 and type(spec) is dict and len(spec) == 1)
    action, value = next(iter(spec.items()))
    if action == "object":
        require(type(value) is dict and len(value) <= WIDTH)
        seen = set()
        fields = []
        for name, child in value.items():
            folded = normalized(name)
            require(re.fullmatch(r"[^\W\d]\w*", name) and folded not in seen)
            seen.add(folded)
            rule = _rule(child, depth + 1, budget)
            if _mandatory_removal(folded):
                require(rule.action == "remove")
            if rule.action == "allow":
                require(folded in ("status", "category", "enabled"))
            fields.append((name, rule))
        return Rule(action, fields=tuple(fields))
    if action == "array":
        item = _rule(value, depth + 1, budget)
        require(item.action not in ("remove", "allow"))
        return Rule(action, item=item)
    if action == "remove":
        require(value is True)
        return Rule(action)
    if action == "replace":
        require(value in ("email", "text", "integer", "number", "boolean", "null"))
        return Rule(action, values=(value,))
    require(action == "allow" and type(value) is list and 0 < len(value) <= WIDTH)
    for item in value:
        require(type(item) is bool or item in ("open", "closed", "standard", "premium"))
    require(len(set(value)) == len(value))
    return Rule(action, values=tuple(value))


def _compile(spec: dict, settings: Settings) -> Policy:
    require(type(spec) is dict and set(spec) == {
        "api_id", "environment", "method", "template", "revision", "query", "body"
    })
    route = Route(**{key: spec[key] for key in ("api_id", "environment", "method", "template", "revision")})
    require(type(route.api_id) is int and type(route.revision) is int and 1 <= route.revision <= 2147483647)
    require(route.environment == settings.environment and route.environment in ("test", "development"))
    require(route.method in ("GET", "POST"))
    if route.api_id == settings.proxy_original_api_id:
        routes = DEMO_ROUTES if route.method == "GET" else DEMO_POST_ROUTES
        origin, key, maximum = "http://127.0.0.1:9001", None, 0
    else:
        profile = next(p for p in settings.proxy_profiles if p.api_id == route.api_id)
        require(route.method == "GET")
        routes = profile.routes
        origin, key, maximum = profile.origin, profile.query_key, profile.query_max
    require(route.template in routes and route.template not in ("/health", "/payments"))
    params = re.findall(r"\{([^}]+)\}", route.template)
    require(len(set(map(normalized, params))) == len(params))
    query = spec["query"]
    require(query == "remove" or (
        key and not _mandatory_removal(key) and query in ("presence", "one")
    ))
    body = None
    if route.method == "POST":
        body = _rule(spec["body"], 1, [NODES])
        require(body.action == "object")
    else:
        require(spec["body"] is None)
    return Policy(route, origin, key, maximum, query, body)


def configure(settings: Settings) -> Configuration:
    try:
        if settings.shield_enabled is not True:
            return Configuration("disabled" if settings.shield_enabled is False else "invalid_activation")
        raw = settings.shield_policies
        if not raw.strip():
            return Configuration("empty_policy")
        require(len(raw.encode()) <= LIMIT)
        specs = json.loads(raw, object_pairs_hook=unique)
        require(type(specs) is list and 0 < len(specs) <= 64)
        policies = tuple(_compile(spec, settings) for spec in specs)
        selectors = {(p.route.api_id, p.route.method, p.route.template) for p in policies}
        if len(selectors) != len(policies):
            return Configuration("policy_conflict")
        return Configuration("enabled", policies)
    except Exception:
        return Configuration("invalid_policy")
