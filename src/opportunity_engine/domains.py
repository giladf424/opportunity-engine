"""Site of a web address, for counting independent sources."""

from functools import lru_cache
from urllib.parse import urlsplit

import tldextract

# The bundled public suffix list only: no download, no cache file.
_EXTRACT = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)


@lru_cache(maxsize=4096)
def site_of(domain: str) -> str:
    """Return the registrable domain of a host name, so subdomains count as their site.

    Examples: `prod.sustainableplastics.com` gives `sustainableplastics.com`, and
    `www.bpf.co.uk` gives `bpf.co.uk`. A host with no public suffix (an IP address,
    `localhost`, a test domain) is returned lowercased and without a leading `www.`.
    """
    host = domain.strip().lower().rstrip(".")
    registrable = _EXTRACT(host).top_domain_under_public_suffix
    if registrable:
        return registrable
    return host.removeprefix("www.")


def site_of_url(url: str) -> str:
    """Return the site of the host in a URL. A URL with no host is returned as given."""
    host = urlsplit(url).hostname
    return site_of(host) if host else url
