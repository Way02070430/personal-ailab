#!/usr/bin/env python3
"""OpenSSH ProxyCommand helper clamping TCP_MAXSEG to avoid WSL2/TUN PMTU blackholes."""
import argparse
import os
import selectors
import socket

DEFAULT_MAXSEG = 1360


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host")
    parser.add_argument("port", type=int)
    parser.add_argument("--maxseg", type=int, default=DEFAULT_MAXSEG)
    args = parser.parse_args(argv)
    if not (536 <= args.maxseg <= 1460):
        parser.error("--maxseg must be between 536 and 1460")
    return args


def open_clamped_socket(
    host: str,
    port: int,
    maxseg: int = DEFAULT_MAXSEG,
    timeout: float = 10.0,
) -> socket.socket:
    last_error: OSError | None = None
    for family, socktype, proto, _, sockaddr in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
        sock = socket.socket(family, socktype, proto)
        try:
            sock.settimeout(timeout)
            if hasattr(socket, "TCP_MAXSEG"):
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_MAXSEG, maxseg)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.connect(sockaddr)
            sock.settimeout(None)
            return sock
        except OSError as exc:
            last_error = exc
            sock.close()
    raise ConnectionError(f"Unable to connect to {host}:{port}") from last_error


def _write_all_fd(fd: int, payload: bytes) -> None:
    view = memoryview(payload)
    while view:
        written = os.write(fd, view)
        view = view[written:]


def relay_stdio(sock: socket.socket, in_fd: int = 0, out_fd: int = 1) -> None:
    os.set_blocking(sock.fileno(), False)
    with selectors.DefaultSelector() as sel:
        sel.register(in_fd, selectors.EVENT_READ, "stdin")
        sel.register(sock, selectors.EVENT_READ, "socket")
        while True:
            for key, _ in sel.select():
                if key.data == "stdin":
                    chunk = os.read(in_fd, 32768)
                    if not chunk:
                        sel.unregister(in_fd)
                        sock.shutdown(socket.SHUT_WR)
                        continue
                    sock.setblocking(True)
                    sock.sendall(chunk)
                    sock.setblocking(False)
                else:
                    data = sock.recv(32768)
                    if not data:
                        return
                    _write_all_fd(out_fd, data)


def main(argv=None) -> None:
    args = parse_args(argv)
    with open_clamped_socket(args.host, args.port, args.maxseg) as sock:
        relay_stdio(sock)


if __name__ == "__main__":
    main()
