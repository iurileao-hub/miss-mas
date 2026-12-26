"""Hears whoever knocks, by TCP or UDP, on one port of this machine."""

import socket
import threading
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def listener() -> Iterator[tuple[int, set[str]]]:
    heard: set[str] = set()
    tcp, udp = socket.create_server(("127.0.0.1", 0)), socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    port = tcp.getsockname()[1]
    udp.bind(("127.0.0.1", port))

    def answer():
        while True:
            try:
                line, _ = tcp.accept()
                line.settimeout(1)
                heard.add(line.recv(200).split(b" ")[1].decode())
                line.close()
            except (TimeoutError, IndexError):
                continue
            except OSError:
                return

    def listen():
        while True:
            try:
                udp.recv(200)
                heard.add("webrtc")
            except OSError:
                return

    for work in (answer, listen):
        threading.Thread(target=work, daemon=True).start()
    try:
        yield port, heard
    finally:
        tcp.close()
        udp.close()
