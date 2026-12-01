"""
Which requests come from the workshop network.

PIN lock/unlock and the idle lock are only offered there (the PIN may also be a
member's door code), and SSO asks for a fresh login there (shared PCs). The rules
are the settings group "workshop_network":

- with cloudflare_is_external, a request carrying a header the Cloudflare edge sets
  (tunnel / Access) is outside. A client cannot remove these headers; adding them
  on the LAN only disables PIN unlock for itself.
- with workshop_networks, only client IPs in one of the ranges are inside. The
  client IP is the address nginx reports (X-Real-IP from the proxy in front, e.g.
  the real visitor behind a Cloudflare tunnel).
"""

import ipaddress

from flask import request

from app.schemas import WorkshopNetworkSettings
from app.services import runtime_settings
from app.services.login_rate_limit import client_ip

_CLOUDFLARE_HEADERS = ("Cf-Ray", "Cf-Connecting-Ip", "Cf-Access-Jwt-Assertion")


def request_via_cloudflare() -> bool:
    return any(request.headers.get(name) for name in _CLOUDFLARE_HEADERS)


def is_workshop_request(settings: WorkshopNetworkSettings | None = None) -> bool:
    s = settings or runtime_settings.load(runtime_settings.WORKSHOP_NETWORK)
    if s.cloudflare_is_external and request_via_cloudflare():
        return False
    networks = s.networks()
    if not networks:
        return True
    try:
        address = ipaddress.ip_address(client_ip())
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return any(address in network for network in networks)
