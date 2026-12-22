"""Fetch only public HTTP(S) documents. Connect to the exact IP we inspected."""

import ipaddress
import re
import socket
import time
from urllib.parse import quote, urljoin, urlsplit

import certifi
import urllib3
from bs4 import BeautifulSoup
from fastapi import HTTPException

MAX_BYTES = 2_000_000


def public_target(url):
    try:
        if re.search(r"[\x00-\x20\\]", url) or len(url) > 2048:
            raise ValueError
        u = urlsplit(url)
        if u.scheme not in ("https", "http") or u.username is not None or not u.hostname:
            raise ValueError
        host = u.hostname.encode("idna").decode("ascii")
        port = 443 if u.scheme == "https" else 80
        if (
            u.port is not None
            and u.port != port
            or "%" in host
            or not re.fullmatch("[a-zA-Z0-9.:-]+", host)
        ):
            raise ValueError
        ips = [
            ipaddress.ip_address(x[4][0])
            for x in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        ]
        if not ips or any(
            not i.is_global
            or i.is_multicast
            or i.is_reserved
            or getattr(i, "ipv4_mapped", None)
            or getattr(i, "sixtofour", None)
            for i in ips
        ):
            raise ValueError
        target = quote(
            (u.path or "/") + ("?" + u.query if u.query else ""), safe="/?&=:%+,;@!$'()*~"
        )
        return host, port, str(min(ips, key=lambda ip: ip.version)), target
    except OSError:
        raise HTTPException(
            422, "Unable to resolve this host. Check the URL or paste the text instead."
        )
    except (ValueError, UnicodeError):
        raise HTTPException(422, "Enter a public article URL with a standard HTTP or HTTPS port.")


def fetch(url):
    start = time.monotonic()
    for _ in range(4):
        host, port, ip, path = public_target(url)
        opts = {"timeout": urllib3.Timeout(connect=4, read=6), "retries": False}
        if port == 443:
            pool = urllib3.HTTPSConnectionPool(
                ip,
                443,
                server_hostname=host,
                assert_hostname=host,
                cert_reqs="CERT_REQUIRED",
                ca_certs=certifi.where(),
                **opts,
            )
        else:
            pool = urllib3.HTTPConnectionPool(ip, 80, **opts)
        try:
            with pool.urlopen(
                "GET",
                path,
                headers={
                    "Host": host,
                    "User-Agent": "TruthLens/1.0 article reader",
                    "Accept-Encoding": "identity",
                },
                redirect=False,
                preload_content=False,
            ) as r:
                if r.status in (301, 302, 303, 307, 308) and r.headers.get("Location"):
                    url = urljoin(url, r.headers["Location"])
                    continue
                if (
                    r.status != 200
                    or "text/html" not in r.headers.get("Content-Type", "").lower()
                    or r.headers.get("Content-Encoding", "identity") != "identity"
                ):
                    raise HTTPException(
                        422,
                        "This site did not return readable HTML. Paste the article text instead.",
                    )
                content = bytearray()
                for chunk in r.stream(32768, decode_content=False):
                    content.extend(chunk)
                    if len(content) > MAX_BYTES or time.monotonic() - start > 16:
                        raise HTTPException(
                            422, "The page is too large or slow. Paste the text instead."
                        )
                return parse(bytes(content), url)
        except (urllib3.exceptions.HTTPError, OSError):
            raise HTTPException(
                422, "Could not reach this website. Paste its article text instead."
            )
        finally:
            pool.close()
    raise HTTPException(422, "Too many redirects. Paste the article text instead.")


def parse(content, url):
    soup = BeautifulSoup(content, "html.parser")
    for el in soup.select("nav,script,style,noscript,aside,footer,form"):
        el.decompose()
    main = soup.find("article") or soup.find("main") or soup
    h = main.find("h1") or soup.find("h1") or soup.title
    title = h.get_text(" ", strip=True)[:350] if h else ""
    parts = [p.get_text(" ", strip=True) for p in main.find_all("p")]
    body = "\n\n".join(p for p in parts if len(p) > 35)
    if len(body) < 160:
        raise HTTPException(
            422,
            "No article found. The page may require a login or JavaScript. Paste the text instead.",
        )
    return {
        "text": (title + "\n\n" + body).strip()[:30000],
        "url": url,
        "truncated": len(title) + len(body) + 2 > 30000,
    }
