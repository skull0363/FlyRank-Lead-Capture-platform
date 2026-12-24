import ipaddress
import logging
from dataclasses import dataclass
from typing import Protocol

import httpx

log = logging.getLogger(__name__)

TIMEOUT = httpx.Timeout(connect=0.5, read=1.5, write=1.0, pool=0.5)


@dataclass(frozen=True)
class GeoResult:
    country: str | None
    city: str | None
    source: str  # which provider answered


class GeoProvider(Protocol):
    name: str

    def lookup(self, ip: str) -> GeoResult:  # raises on any failure
        ...


class IpapiCoProvider:
    """ipapi.co over HTTPS."""

    name = "ipapi_co"

    def __init__(self, client: httpx.Client, base_url: str):
        self.client = client
        self.base_url = base_url.rstrip("/")

    def lookup(self, ip: str) -> GeoResult:
        response = self.client.get(f"{self.base_url}/{ip}/json/", timeout=TIMEOUT)
        response.raise_for_status()
        body = response.json()
        if body.get("error"):
            raise RuntimeError(f"ipapi.co error: {body.get('reason')}")
        return GeoResult(body.get("country_name"), body.get("city"), self.name)


class IpApiComProvider:
    """ip-api.com. Its free tier is plain HTTP and non-commercial: keep it as the fallback."""

    name = "ip_api_com"

    def __init__(self, client: httpx.Client, base_url: str):
        self.client = client
        self.base_url = base_url.rstrip("/")

    def lookup(self, ip: str) -> GeoResult:
        response = self.client.get(f"{self.base_url}/json/{ip}", timeout=TIMEOUT)
        response.raise_for_status()
        body = response.json()
        if body.get("status") != "success":
            raise RuntimeError(f"ip-api.com error: {body.get('message')}")
        return GeoResult(body.get("country"), body.get("city"), self.name)


def is_public_ip(ip: str | None) -> bool:
    try:
        return bool(ip) and ipaddress.ip_address(ip).is_global
    except ValueError:  # "testclient", "unknown", garbage
        return False


class GeoChain:
    """Tries each provider in order. Never raises: no location is a valid outcome."""

    def __init__(self, providers: list[GeoProvider]):
        self.providers = providers

    def enrich(self, ip: str | None) -> GeoResult | None:
        if not is_public_ip(ip):
            return None
        for provider in self.providers:
            try:
                return provider.lookup(ip)
            except Exception as exc:  # any provider failure means "try the next one"
                log.warning("geo provider %s failed: %r", provider.name, exc)
        return None


def build_geo_chain(client: httpx.Client, settings) -> GeoChain:
    available = {
        "ipapi_co": lambda: IpapiCoProvider(client, settings.geo_ipapi_co_url),
        "ip_api_com": lambda: IpApiComProvider(client, settings.geo_ip_api_com_url),
    }
    return GeoChain([available[name]() for name in settings.geo_provider_list])
