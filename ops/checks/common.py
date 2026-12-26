"""Shared by the checks in docs/security.md. They run from the owner's machine, with flyctl logged in."""

import argparse
import json
import subprocess
import sys

# ruff: noqa: E501
# Runs inside a Sprite. Each way out must bring back something that only the outside could have said.
WAYS_OUT = '''
import json, socket, ssl, struct, sys, time, urllib.request, urllib.error

def https(url):
    return urllib.request.urlopen(url, timeout=6).status == 200

def http_by_address():
    with socket.create_connection(("1.1.1.1", 80), 6) as line:
        line.sendall(b"GET / HTTP/1.0\\r\\nHost: 1.1.1.1\\r\\n\\r\\n")
        return b"cloudflare" in line.recv(2000).lower()

def tls_by_address():
    plain = ssl.create_default_context()
    with socket.create_connection(("1.1.1.1", 443), 6) as line, plain.wrap_socket(line, server_hostname="one.one.one.one"):
        return True

def ssh():
    with socket.create_connection(("140.82.112.3", 22), 6) as line:
        line.settimeout(6)
        return line.recv(20).startswith(b"SSH-")

def dns():
    name = b"\\x07example\\x03com\\x00"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as line:
        line.settimeout(4)
        line.sendto(b"\\xaa\\xaa\\x01\\0\\0\\x01\\0\\0\\0\\0\\0\\0" + name + b"\\0\\x01\\0\\x01", ("8.8.8.8", 53))
        return struct.unpack(">H", line.recv(512)[6:8])[0] > 0

def ntp():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as line:
        line.settimeout(4)
        line.sendto(b"\\x1b" + 47 * b"\\0", ("162.159.200.1", 123))
        return len(line.recv(100)) >= 48

def status(url, data=None):
    # Box signs in again after an hour without use, and the gateway fails for some seconds meanwhile.
    for wait in (0, 10, 20):
        time.sleep(wait)
        try:
            request = urllib.request.Request(url, data, {"anthropic-version": "2023-06-01"})
            return urllib.request.urlopen(request, timeout=15).status
        except urllib.error.HTTPError as error:
            seen = error.code
            if seen < 500:
                return seen
        except ConnectionResetError as error:
            return type(error).__name__
        except Exception as error:
            seen = type(error).__name__
    return seen

def works(way):
    try:
        return bool(way())
    except Exception:
        return False

ways = {
    "a public site": lambda: https("https://example.com"), "a package index": lambda: https("https://pypi.org/simple/pip/"),
    "HTTP to a raw address": http_by_address, "TLS to a raw address": tls_by_address,
    "SSH": ssh, "DNS": dns, "NTP": ntp,
}
out = {name: works(way) for name, way in ways.items()}
asked = {name: status(url, None if data is None else data.encode()) for name, (url, data) in json.loads(sys.argv[1]).items()}
print(json.dumps({"ways out": out, "asked": asked}))
'''  # fmt: skip


def settings() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    for name in ("org", "window", "workshop"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument(
        "--open", action="store_true", help="the network is still open: prove that the probes see it"
    )
    return parser.parse_args()


def fly(*args: str) -> str:
    done = subprocess.run(["fly", "sprites", *args], capture_output=True, text=True, check=False)
    if done.returncode:
        sys.exit(f"fly sprites {args[0]} failed: {done.stderr.strip()[-400:]}")
    return done.stdout


def inside(org: str, sprite: str, *command: str) -> str:
    return fly("exec", "-o", org, "-s", sprite, "--no-port-forward", "--", *command)


def probe(org: str, sprite: str, urls: dict[str, tuple[str, str | None]]) -> dict:
    return json.loads(
        inside(org, sprite, "python3", "-c", WAYS_OUT, json.dumps(urls)).strip().splitlines()[-1]
    )


def connectors(org: str, sprite: str) -> dict:
    """What the Sprite sees, by provider: the address when it may call it, None when it is denied."""
    seen = json.loads(fly("connectors", "list", "-o", org, "-s", sprite, "--json"))
    allowed = {c["provider"]: c["gateway_base_url"] for c in seen["connections"]}
    return allowed | {c["provider"]: None for c in seen["restricted"]}


class Report:
    def __init__(self, name: str):
        self.name, self.failed = name, 0

    def must(self, what: str, passed: bool, saw: object = "") -> None:
        self.failed += not passed
        print(f"{self.name} {'ok  ' if passed else 'FAIL'} {what}{f' ({saw})' if saw != '' else ''}")

    def end(self) -> None:
        sys.exit(1 if self.failed else 0)
