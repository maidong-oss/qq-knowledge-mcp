"""Strict read-only NapCat boundary and DNS-pinned HTTPS downloads."""

from __future__ import annotations

import ipaddress
import json
import socket
import time
from urllib.parse import urlsplit

import httpx

from .config import Settings

READ_ACTIONS = frozenset(
    {
        "get_group_info",
        "get_group_msg_history",
        "get_group_root_files",
        "get_group_files_by_folder",
        "get_group_file_url",
    }
)
PARAMETERS = {
    "get_group_info": {"group_id"},
    "get_group_msg_history": {
        "group_id",
        "count",
        "message_seq",
        "reverseOrder",
        "reverse_order",
        "disable_get_url",
        "parse_mult_msg",
    },
    "get_group_root_files": {"group_id", "file_count"},
    "get_group_files_by_folder": {"group_id", "folder_id", "file_count"},
    "get_group_file_url": {"group_id", "file_id", "busid"},
}
MAX_API_BYTES = 8 * 1024 * 1024


class NapCatError(RuntimeError):
    """Safe diagnostic: never includes response text, URLs or credentials."""


def validate_loopback_url(url: str) -> str:
    p = urlsplit(url)
    if p.scheme != "http" or p.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("QQK_NAPCAT_URL must be a loopback HTTP URL")
    if (
        p.username is not None
        or p.password is not None
        or p.query
        or p.fragment
        or p.path not in ("", "/")
    ):
        raise ValueError("QQK_NAPCAT_URL must not include credentials, paths or query")
    port = p.port or 80
    # Do not trust a hosts-file/DNS override for localhost.
    host = "[::1]" if p.hostname == "::1" else "127.0.0.1"
    return f"http://{host}:{port}"


def validate_download_url(url: str, allowed_hosts: tuple[str, ...]) -> str:
    p = urlsplit(url)
    host = (p.hostname or "").lower()
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("IP address download URLs are not allowed")
    if (
        p.scheme != "https"
        or not host
        or host not in allowed_hosts
        or p.username is not None
        or p.password is not None
        or p.fragment
        or p.port not in (None, 443)
        or any(ord(c) < 33 for c in url)
        or "\\" in url
    ):
        raise ValueError("Download URL is not approved")
    return url


def public_addresses(host: str) -> list[str]:
    """Resolve once; deny mixed public/private DNS answers as well as special IPs."""
    addresses = list(
        dict.fromkeys(row[4][0] for row in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM))
    )
    if not addresses:
        raise ValueError("Download host has no address")
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if (
            not ip.is_global
            or ip.is_multicast
            or ip.is_reserved
            or getattr(ip, "ipv4_mapped", None)
            or getattr(ip, "sixtofour", None)
            or getattr(ip, "teredo", None)
            or (ip.version == 6 and ip not in ipaddress.ip_network("2000::/3"))
        ):
            raise ValueError("Download host resolves to a prohibited address")
    return addresses


def _read_bounded(response: httpx.Response, limit: int, deadline: float) -> bytes:
    if response.is_redirect:
        raise NapCatError("redirect_refused")
    if response.status_code != 200:
        raise NapCatError("http_error")
    if response.headers.get("content-encoding", "identity").lower() != "identity":
        raise NapCatError("http_compression_refused")
    try:
        announced = int(response.headers.get("content-length", "0"))
    except ValueError:
        raise NapCatError("invalid_content_length") from None
    if announced < 0 or announced > limit:
        raise NapCatError("response_too_large")
    chunks, size = [], 0
    # Check every incoming chunk; buffering to a large fixed size would let a
    # slow trickle evade the overall deadline while staying below socket timeout.
    for chunk in response.iter_bytes():
        size += len(chunk)
        if size > limit or time.monotonic() > deadline:
            raise NapCatError("response_limit_exceeded")
        chunks.append(chunk)
    return b"".join(chunks)


class NapCatClient:
    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
        download_transport: httpx.BaseTransport | None = None,
    ):
        settings.require_groups()
        self.settings = settings
        self.download_transport = download_transport
        base_url = validate_loopback_url(settings.napcat_url)
        if not settings.napcat_token or any(ord(c) < 32 for c in settings.napcat_token):
            raise ValueError("Set a valid QQK_NAPCAT_TOKEN before accessing NapCat")
        self.http = httpx.Client(
            base_url=base_url,
            headers={
                "Authorization": f"Bearer {settings.napcat_token}",
                "Accept-Encoding": "identity",
            },
            timeout=15,
            trust_env=False,
            follow_redirects=False,
            transport=transport,
        )

    def close(self) -> None:
        self.http.close()

    def __enter__(self) -> NapCatClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def call(self, action: str, payload: dict) -> dict:
        if action not in READ_ACTIONS:
            raise PermissionError("Not a read-only action")
        self.settings.check_group(payload.get("group_id"))
        if set(payload) - PARAMETERS[action]:
            raise ValueError("Unsupported API parameters")
        try:
            with self.http.stream("POST", f"/{action}", json=payload) as response:
                raw = _read_bounded(response, MAX_API_BYTES, time.monotonic() + 30)
            body = json.loads(raw)
            if (
                not isinstance(body, dict)
                or body.get("status") != "ok"
                or type(body.get("retcode")) is not int
                or body["retcode"] != 0
                or not isinstance(body.get("data"), dict)
            ):
                raise NapCatError("invalid_or_failed_response")
            return body["data"]
        except (httpx.HTTPError, ValueError, OSError):
            raise NapCatError("request_failed") from None

    def download(self, url: str) -> bytes:
        try:
            validate_download_url(url, self.settings.allowed_download_hosts)
            host = urlsplit(url).hostname
            address = public_addresses(host)[0]
            # Connect ONLY to the validated numeric address, preserving Host, SNI
            # and certificate hostname verification. No second DNS lookup/rebinding.
            pinned = httpx.URL(url).copy_with(host=address)
            with httpx.Client(
                timeout=30,
                trust_env=False,
                follow_redirects=False,
                transport=self.download_transport,
            ) as client:
                with client.stream(
                    "GET",
                    pinned,
                    headers={"Host": host, "Accept-Encoding": "identity"},
                    extensions={"sni_hostname": host},
                ) as response:
                    return _read_bounded(
                        response, self.settings.max_file_bytes, time.monotonic() + 60
                    )
        except (httpx.HTTPError, ValueError, OSError):
            raise NapCatError("download_failed") from None
