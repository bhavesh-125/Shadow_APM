import re
from uuid import UUID

from backend.app.shield.contracts import WIDTH, Metadata, Object, Reject, Route
from backend.app.shield.policy import Policy, normalized, require


# Names are declarations for removal. Values never participate in projection.
REMOVE_HEADERS = frozenset({
    "authorization", "proxy-authorization", "cookie", "set-cookie", "x-api-key",
    "api-key", "baggage", "traceparent", "tracestate", "forwarded", "x-forwarded-for",
    "x-forwarded-host", "x-forwarded-proto", "x-real-ip", "x-correlation-id",
    "host", "user-agent", "accept", "accept-encoding", "accept-language",
    "connection", "content-type", "content-length",
})


def query_options(policy: Policy) -> tuple[Object, ...]:
    empty = Object(())
    if policy.query_action == "remove":
        return (empty,)
    value = True if policy.query_action == "presence" else 1
    return empty, Object(((policy.query_key, value),))


def project_metadata(
    policy: Policy, route: Route, origin: str, correlation: UUID, path: str,
    headers: tuple[tuple[str, str], ...], query: str = "",
) -> Metadata | Reject:
    """Project trusted metadata after independent Stage 3 authorization."""
    try:
        require(type(route) is Route and route == policy.route and origin == policy.origin)
        require(type(route.api_id) is int and type(route.revision) is int)
        require(type(correlation) is UUID and correlation.version == 4)
        require(type(path) is str and len(path) <= 65536 and path.isascii())
        segments = policy.route.template.split("/")
        actual = path.split("/", len(segments))
        require(len(actual) == len(segments))
        for value, segment in zip(actual, segments):
            if segment.startswith("{"):
                require(value.isdecimal())
            else:
                require(value == segment)

        require(type(headers) is tuple and len(headers) <= WIDTH)
        seen = set()
        for name, _ in headers:
            require(name.isascii())
            key = normalized(name)
            require(key in REMOVE_HEADERS and key not in seen)
            seen.add(key)

        require(type(query) is str and len(query) <= 43)
        if query:
            key, separator, value = query.partition("=")
            require(policy.query_key and key == "?" + policy.query_key and separator)
            require(re.fullmatch("[1-9][0-9]{0,8}", value) and int(value) <= policy.query_max)
        projected = query_options(policy)[-1 if query else 0]
        media = "application/json" if policy.route.method == "POST" else None
        return Metadata(policy.route, correlation, media, projected)
    except Exception:
        return Reject.SOURCE
