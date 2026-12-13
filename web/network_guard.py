"""Public-address-only networking for an isolated Python downloader process.

Install only in the dedicated child, never in the desktop/server interpreter.
The socket audit enforces resolved numeric peer addresses on every connect,
including redirects, manifests and extractor subrequests. Native transports
and external downloaders are excluded. Only the exact restricted Deno stdin
solver command and its version query are permitted.
"""
import ipaddress
import socket
import sys
from urllib.parse import urlsplit

def public_ip(value):
    try:
        address=ipaddress.ip_address(value.split('%')[0])
        return address.is_global and not address.is_multicast and not (getattr(address,'ipv4_mapped',None) and not address.ipv4_mapped.is_global)
    except (ValueError,AttributeError):return False

def validate_url(url):
    value=urlsplit(url)
    if value.scheme not in ('https','http') or not value.hostname or value.username or value.password:
        raise ValueError('url_not_public_http')
    port=value.port or (443 if value.scheme=='https' else 80)
    if port not in (80,443):raise ValueError('url_port_not_allowed')
    addresses=socket.getaddrinfo(value.hostname,port,type=socket.SOCK_STREAM)
    if not addresses or any(not public_ip(x[4][0]) for x in addresses):raise ValueError('url_private_address')
    return url

def install(js_path=None):
    def audit(event,args):
        if event=='socket.connect':
            sock,address=args
            if sock.family not in (socket.AF_INET,socket.AF_INET6) or not isinstance(address,tuple) or not public_ip(address[0]) or address[1] not in (80,443):
                raise PermissionError('network_peer_denied')
        elif event in ('subprocess.Popen','os.posix_spawn'):
            # Python 3.14/glibc may emit both events for one Popen call.
            # Apply the same exact executable/argv policy to either launch path.
            from web.js_runtime import allowed_command
            if allowed_command(args[0],args[1],js_path):return
            raise PermissionError('external_downloader_disabled')
        elif event=='os.system':
            raise PermissionError('external_downloader_disabled')
    sys.addaudithook(audit)
