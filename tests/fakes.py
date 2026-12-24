from app.services.geo import GeoResult


class FakeGeoProvider:
    """A geo provider you can switch off with one line: `provider.up = False`."""

    def __init__(self, name: str, country: str = "Testland", city: str = "Testville"):
        self.name = name
        self.country = country
        self.city = city
        self.up = True
        self.calls: list[str] = []

    def lookup(self, ip: str) -> GeoResult:
        self.calls.append(ip)
        if not self.up:
            raise ConnectionError(f"{self.name} is down")
        return GeoResult(self.country, self.city, self.name)


class FakeNotifier:
    """Records what it was asked to send; fails on demand."""

    def __init__(self, fail: bool = False):
        self.fail = fail
        self.sent: list[tuple[str, str]] = []

    def send_confirmation(self, to: str, widget_title: str) -> None:
        if self.fail:
            raise RuntimeError("smtp is down")
        self.sent.append((to, widget_title))
