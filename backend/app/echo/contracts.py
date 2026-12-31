"""Only the trusted startup supervisor supplies grants. No request configuration."""
from dataclasses import dataclass
import json
import re
from uuid import UUID

from backend.app.shield.policy import Policy


def require(ok):
    if not ok:
        raise ValueError("echo_denied")


def unique(items):
    result = dict(items)
    require(len(items) == len(result))
    return result


def sandbox_url(value):
    return bool(re.fullmatch(r"http://127\.0\.0\.1:(?:9002|93[0-9]{2})(?:/[a-zA-Z0-9_-]+)*", value))


@dataclass(frozen=True, slots=True, repr=False)
class Grant:
    run: UUID
    source: int
    sandbox: int
    port: int
    base: str
    template: str
    path: str
    revision: int
    dataset: str
    route_key: str
    seconds: int
    budget: int
    pid: int
    synthetic: bool
    safe_read: bool
    egress_restricted: bool

    @property
    def url(self):
        return f"http://127.0.0.1:{self.port}{self.base}"

    def check(self, policy: Policy, settings):
        for field in (self.source, self.sandbox, self.revision, self.pid, self.port,
                      self.seconds, self.budget):
            require(type(field) is int and 0 < field <= 2147483647)
        require(self.synthetic is self.safe_read is self.egress_restricted is True)
        require(self.budget <= 5000 and self.seconds <= 900 and self.source != self.sandbox)
        require(self.run.version == 4 and self.port in (9002, *range(9300, 9400)))
        require(sandbox_url(self.url) and len(self.base) <= 100)
        require(self.path.startswith(self.base + "/") and len(self.path) <= 255)
        require(re.fullmatch(r"(/[A-Za-z0-9_-]+)+", self.path))
        for key in (self.dataset, self.route_key):
            require(re.fullmatch(r"[a-z][a-z_]{0,31}", key))
        route = policy.route
        require(route.api_id == self.source and route.environment == settings.environment
                and route.environment in ("development", "test") and route.method == "GET"
                and route.template == self.template and route.revision == self.revision)
        require(self.sandbox != settings.proxy_original_api_id
                and all(p.api_id != self.sandbox for p in settings.proxy_profiles))


def parse(raw, policies, settings):
    require(type(raw) is str and 0 < len(raw.encode()) <= 16384)
    data = json.loads(raw, object_pairs_hook=unique)
    data["run"] = UUID(data["run"])
    grant = Grant(**data)
    policy, = (p for p in policies if p.route.api_id == grant.source and
               p.route.method == "GET" and p.route.template == grant.template)
    grant.check(policy, settings)
    return grant, policy
