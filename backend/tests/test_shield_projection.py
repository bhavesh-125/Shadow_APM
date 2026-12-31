import json
from dataclasses import asdict, replace
from uuid import uuid4

import pytest

from backend.app.config import LocalProfile
from backend.app.shield.contracts import Candidate, Object, Reject
from backend.app.shield.policy import configure
from backend.app.shield.projection import REMOVE_HEADERS, project_metadata
from backend.tests.test_shield_policy import config, spec


def catalog(action="presence"):
    template = "/catalog/items/{item_id}"
    profile = LocalProfile(api_id=8, port=9201, base_path="/catalog", routes=(template,),
                           query_key="page", query_max=100)
    raw = json.dumps([spec(api_id=8, template=template, query=action)])
    return configure(config(raw, proxy_profiles=(profile,))).policies[0]


def project(policy, **changes):
    args = dict(route=policy.route, origin=policy.origin, correlation=uuid4(),
                path="/catalog/items/784512", headers=(), query="?page=97")
    return project_metadata(policy, **dict(args, **changes))


@pytest.mark.parametrize("action,value", [("presence", True), ("one", 1), ("remove", None)])
def test_candidate_exclusion(action, value):
    policy = catalog(action)
    headers = tuple((name.upper(), "header-private-" + name) for name in REMOVE_HEADERS)
    meta = project(policy, headers=headers)
    candidate = Candidate(meta, None)
    assert meta.route.template == "/catalog/items/{item_id}"
    assert meta.query == Object(()) if value is None else meta.query.fields[0][1] is value
    for marker in ("header-private", "127.0.0.1", "?page=97", "/items/784512"):
        assert marker not in str(asdict(candidate))
    assert project(policy, query="").query == Object(())


@pytest.mark.parametrize("path", ["/catalog/items/%31", "/catalog/items/１２",
                                  "/catalog/items/1?x=2", "//catalog/items/1",
                                  "http://example.invalid/catalog/items/1", "/catalog/items/1/"])
def test_bad_path(path):
    assert project(catalog(), path=path) is Reject.SOURCE


@pytest.mark.parametrize("query", ["?page=101", "?page=0", "?page=01", "?Page=1",
                                   "?page=1&page=2", "?other=1", "?page=%31", "x" * 44])
def test_query_rejection(query):
    assert project(catalog(), query=query) is Reject.SOURCE


@pytest.mark.parametrize("names", [("x-unknown",), ("Host", "host"), ("Ｈost",),
                                   ("x_api_key",), ("x" * 65,), ("host",) * 33])
def test_undeclared_or_duplicate(names):
    assert project(catalog(), headers=tuple((name, "v") for name in names)) is Reject.SOURCE


def test_binding_and_boundary():
    policy = catalog()
    assert project(policy, query="?page=100").query.fields == (("page", True),)
    assert project(policy, origin="http://127.0.0.1:9202") is Reject.SOURCE
    for change in [dict(api_id=7), dict(revision=2), dict(method="POST"),
                   dict(template="/catalog/other"), dict(environment="development")]:
        assert project(policy, route=replace(policy.route, **change)) is Reject.SOURCE
