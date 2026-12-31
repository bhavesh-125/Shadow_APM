import json
import math
import re
from dataclasses import dataclass
from uuid import UUID

from starlette.requests import Request
from starlette.datastructures import Headers
from backend.app.config import LocalProfile


REQUEST_LIMIT = 1024 * 1024
RESPONSE_LIMIT = 5 * 1024 * 1024
TOKEN = re.compile(r"[!#$%&'*+.^_|\x60~0-9A-Za-z-]+")
SAFE_RESPONSE = {"content-type", "cache-control", "etag", "last-modified"}


class PolicyError(Exception):
    def __init__(self, status: int):
        super().__init__(status)
        self.status = status


@dataclass(frozen=True)
class ValidatedRequest:
    api_id: int
    path: str
    template: str
    headers: dict[str, str]
    method: str = "GET"
    body: bytes = b""
    query: str = ""


@dataclass(slots=True, repr=False)
class ParsedBody:
    """Request-local handoff. Never part of a forwarded request or observation."""

    routes: frozenset[tuple[int, str]]
    limit: int
    value: dict | None = None


def _match_route(path: str, templates: tuple[str, ...]) -> str:
    parts = path.split("/")
    matches = []
    for template in templates:
        segments = template.split("/")
        if len(parts) != len(segments):
            continue
        for value, segment in zip(parts, segments):
            if segment.startswith("{") and segment.endswith("}"):
                if not value.isdecimal():
                    break
            elif value != segment:
                break
        else:
            matches.append(template)
    if len(matches) != 1:
        raise PolicyError(404)
    return matches[0]


def _check_headers(headers: Headers, error: int) -> set[str]:
    for key, value in headers.items():
        if not TOKEN.fullmatch(key) or re.search(r"[\x00-\x1f\x7f]", value):
            raise PolicyError(error)
    named = set()
    for line in headers.getlist("connection"):
        for token in line.lower().split(","):
            token = token.strip()
            if not TOKEN.fullmatch(token):
                raise PolicyError(error)
            named.add(token)
    if named & {"host", "content-length", "transfer-encoding", "upgrade",
                "content-type", "content-encoding", "x-correlation-id"}:
        raise PolicyError(error)
    return named


def _length(headers: Headers, error: int) -> int | None:
    values = headers.getlist("content-length")
    if not values:
        return None
    if len(values) != 1 or "transfer-encoding" in headers:
        raise PolicyError(error)
    if not re.fullmatch(r"[0-9]{1,19}", values[0]):
        raise PolicyError(error)
    return int(values[0])


def request_headers(headers: Headers, correlation_id: UUID, method: str) -> dict[str, str]:
    named = _check_headers(headers, 400)
    size = _length(headers, 400)
    if size and size > REQUEST_LIMIT:
        raise PolicyError(413)
    if (size and method == "GET") or any(key in headers for key in (
        "transfer-encoding", "upgrade", "expect", "trailer"
    )):
        raise PolicyError(400)
    if len(headers.getlist("host")) != 1 or not headers["host"].strip():
        raise PolicyError(400)
    if any(key in headers for key in ("authorization", "cookie", "proxy-authorization")):
        raise PolicyError(403)
    if "content-encoding" in headers or (method == "GET" and "content-type" in headers):
        raise PolicyError(415)

    result = {"accept-encoding": "identity", "x-correlation-id": str(correlation_id)}
    if method == "POST":
        types = headers.getlist("content-type")
        if len(types) != 1 or not re.fullmatch(
            r'application/json(?: *; *charset *= *(?:utf-8|"utf-8"))?', types[0].lower()
        ):
            raise PolicyError(415)
        if size is None:
            raise PolicyError(400)
        result["content-type"] = types[0]
    if "accept" in headers and "accept" not in named:
        result["accept"] = ", ".join(headers.getlist("accept"))
    return result


def _unique_object(pairs: list[tuple]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise PolicyError(400)
    return obj


def _reject_constant(value: str) -> None:
    raise PolicyError(400)


def _finite_number(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise PolicyError(400)
    return parsed


async def validate_request(
    request: Request, templates: tuple[str, ...], correlation_id: UUID,
    post_templates: tuple[str, ...] = (),
    profiles: tuple[LocalProfile, ...] = (),
    parsed: ParsedBody | None = None,
) -> ValidatedRequest:
    raw = request.scope.get("raw_path", b"")
    match = re.fullmatch(rb"/proxy/([1-9][0-9]{0,9})(/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*)", raw)
    if not match or raw.decode("ascii") != request.scope["path"]:
        raise PolicyError(400)
    api_id = int(match[1])
    if api_id > 2147483647:
        raise PolicyError(400)
    profile = next((item for item in profiles if item.api_id == api_id), None)
    if profile:
        templates = profile.routes
        post_templates = ()
    query = ""
    raw_query = request.scope["query_string"]
    if raw_query:
        if not profile or not profile.query_key:
            raise PolicyError(400)
        key, _, value = raw_query.partition(b"=")
        if (key != profile.query_key.encode() or not re.fullmatch(rb"[1-9][0-9]{0,8}", value)
                or int(value) > profile.query_max):
            raise PolicyError(400)
        query = f"?{profile.query_key}={int(value)}"
    if request.method not in ("GET", "POST"):
        raise PolicyError(405)
    path = match[2].decode("ascii")
    if request.method == "POST":
        if not post_templates or path in templates:
            raise PolicyError(405)
        templates = post_templates
    template = _match_route(path, templates)
    incoming = Headers(raw=[(k.lower(), v) for k, v in request.headers.raw])
    headers = request_headers(incoming, correlation_id, request.method)
    if any(not value.isascii() for value in headers.values()):
        raise PolicyError(400)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > REQUEST_LIMIT:
            raise PolicyError(413)
        if chunk and request.method == "GET":
            raise PolicyError(400)
        body.extend(chunk)
    if request.method == "POST":
        if len(body) != _length(incoming, 400):
            raise PolicyError(400)
        try:
            decoded = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_object,
                                 parse_constant=_reject_constant, parse_float=_finite_number)
        except (ValueError, RecursionError):
            raise PolicyError(400) from None
        if not isinstance(decoded, dict):
            raise PolicyError(400)
        if parsed is not None and len(body) <= parsed.limit and (api_id, template) in parsed.routes:
            parsed.value = decoded
    return ValidatedRequest(api_id, path, template, headers, request.method, bytes(body), query)


def response_headers(
    headers: Headers, correlation_id: UUID
) -> tuple[list[tuple[bytes, bytes]], int | None]:
    named = _check_headers(headers, 502)
    size = _length(headers, 502)
    if size is not None and size > RESPONSE_LIMIT:
        raise PolicyError(502)
    if headers.getlist("transfer-encoding") not in ([], ["chunked"]):
        raise PolicyError(502)
    if headers.getlist("content-encoding") not in ([], ["identity"]):
        raise PolicyError(502)
    for key in ("content-type", "etag", "last-modified"):
        if len(headers.getlist(key)) > 1:
            raise PolicyError(502)
    if "content-type" in headers:
        media = headers["content-type"].partition(";")[0].strip().lower()
        if media not in {"application/json", "application/problem+json", "text/plain"}:
            raise PolicyError(502)
    allowed = SAFE_RESPONSE - named
    result = [(k, v) for k, v in headers.raw if k.decode("ascii") in allowed]
    result.append((b"x-correlation-id", str(correlation_id).encode("ascii")))
    return result, size
