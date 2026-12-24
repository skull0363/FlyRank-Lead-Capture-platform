import pytest

from app.services.origins import normalize_origin, origin_allowed


@pytest.mark.parametrize(
    "allowed, origin, expected",
    [
        ("https://shop.com", "https://shop.com", True),
        ("https://shop.com", "https://SHOP.com:443", True),
        ("https://shop.com", "http://shop.com", False),
        ("https://shop.com", "https://shop.com:8443", False),
        ("https://*.shop.com", "https://blog.shop.com", True),
        ("https://*.shop.com", "https://a.b.shop.com", True),
        ("https://*.shop.com", "https://shop.com", False),
        ("https://*.shop.com", "https://evilshop.com", False),
        ("https://*.shop.com", "https://shop.com.evil.net", False),
        ("https://shop.com", "null", False),
        ("http://localhost:5500", "http://localhost:5500", True),
        ("http://localhost:5500", "http://localhost:5501", False),
    ],
)
def test_origin_matching(allowed, origin, expected):
    assert origin_allowed(origin, [allowed]) is expected


@pytest.mark.parametrize(
    "raw, normalised",
    [
        ("https://Example.com", "https://example.com"),
        ("https://example.com/", "https://example.com"),
        ("https://example.com:443", "https://example.com"),
        ("http://example.com:8080", "http://example.com:8080"),
    ],
)
def test_normalize(raw, normalised):
    assert normalize_origin(raw) == normalised


@pytest.mark.parametrize(
    "bad",
    [
        "example.com",
        "ftp://example.com",
        "https://example.com/path",
        "https://example.com?q=1",
        "https://user@example.com",
        "https://*.example.com",
        "https://example.com:99999",
        "null",
    ],
)
def test_normalize_rejects(bad):
    with pytest.raises(ValueError):
        normalize_origin(bad)


def test_wildcards_only_where_allowed():
    assert normalize_origin("https://*.Shop.com", allow_wildcard=True) == "https://*.shop.com"
    with pytest.raises(ValueError):
        normalize_origin("https://a.*.shop.com", allow_wildcard=True)
