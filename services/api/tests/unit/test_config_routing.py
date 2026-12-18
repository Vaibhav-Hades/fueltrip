import pytest
from fueltrip_api.core.config import Settings
from fueltrip_api.core.errors import AppError, ProviderUnavailable
from fueltrip_api.providers.routing import ChainRoutingProvider, LatLon, Route

A, B = LatLon(17.4, 78.5), LatLon(17.9, 79.5)


def ok(name):
    class P:
        def __init__(self):
            self.name = name

        def route(self, s, d, c):
            return Route(1000, 60, [(78.5, 17.4), (79.5, 17.9)], s, d, name, "x")
    return P()


def down(name):
    class P:
        def __init__(self):
            self.name = name

        def route(self, s, d, c):
            raise ProviderUnavailable(name)
    return P()


def no_route(name):
    class P:
        def __init__(self):
            self.name = name

        def route(self, s, d, c):
            raise AppError("route_not_found", 422)
    return P()


@pytest.mark.parametrize("raw,expected", [
    ("postgres://u:p@host/db?sslmode=require", "postgresql+psycopg://u:p@host/db?sslmode=require"),
    ("postgresql://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
    ("postgresql+psycopg://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
])
def test_hosted_database_urls_use_psycopg3(raw, expected):
    assert Settings(database_url=raw).database_url == expected


def test_routing_chain_setting_validated():
    assert Settings(routing_provider="valhalla, osrm").routing_provider == "valhalla,osrm"
    with pytest.raises(ValueError):
        Settings(routing_provider="google")


def test_chain_falls_back_only_when_unavailable():
    assert ChainRoutingProvider([down("a"), ok("b")]).route(A, B, "car").provider == "b"
    assert ChainRoutingProvider([ok("a"), ok("b")]).route(A, B, "car").provider == "a"
    with pytest.raises(ProviderUnavailable):
        ChainRoutingProvider([down("a"), down("b")]).route(A, B, "car")
    with pytest.raises(AppError) as e:  # "no route" is an answer, not an outage
        ChainRoutingProvider([no_route("a"), ok("b")]).route(A, B, "car")
    assert e.value.code == "route_not_found"


def test_fixtures_cannot_be_enabled_in_production():
    with pytest.raises(ValueError):
        Settings(app_env="production", allow_test_fixtures=True)
