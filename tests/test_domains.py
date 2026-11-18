import pytest

from opportunity_engine.domains import site_of, site_of_url


@pytest.mark.parametrize(
    ("domain", "site"),
    [
        ("prod.sustainableplastics.com", "sustainableplastics.com"),
        ("sustainableplastics.com", "sustainableplastics.com"),
        ("bpf.co.uk", "bpf.co.uk"),
        ("www.bpf.co.uk", "bpf.co.uk"),
        ("cfpub.epa.gov", "epa.gov"),
        ("WWW.PTOnline.com.", "ptonline.com"),
        ("localhost", "localhost"),
        ("www.widgetnews.example", "widgetnews.example"),
        ("127.0.0.1", "127.0.0.1"),
    ],
)
def test_site_of(domain: str, site: str) -> None:
    assert site_of(domain) == site


def test_site_of_url() -> None:
    assert (
        site_of_url("https://prod.sustainableplastics.com/news/a?b=1") == "sustainableplastics.com"
    )


def test_site_of_url_without_host() -> None:
    assert site_of_url("not a url") == "not a url"
