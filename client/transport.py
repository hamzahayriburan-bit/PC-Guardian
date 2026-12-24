from contextlib import contextmanager
from OpenSSL import SSL
from cryptography.hazmat.primitives import hashes
import select
import time


def context(server=False):
    ctx = SSL.Context(SSL.TLS_SERVER_METHOD if server else SSL.TLS_CLIENT_METHOD)
    ctx.set_min_proto_version(SSL.TLS1_2_VERSION)
    return ctx


class Channel:
    def __init__(self, conn, sock):
        self.conn = conn
        self.sock = sock
        self.deadline = time.monotonic() + sock.gettimeout()

    def run(self, operation, *args):
        while True:
            try:
                return operation(*args)
            except SSL.WantReadError:
                read, write = [self.sock], []
            except SSL.WantWriteError:
                read, write = [], [self.sock]
            ready = select.select(read, write, [], max(0, self.deadline-time.monotonic()))
            if not any(ready):
                raise TimeoutError()

    def sendall(self, data):
        self.run(self.conn.sendall, data)

    def line(self):
        data = bytearray()
        while len(data) < 16384:
            block = self.run(self.conn.recv, 16384-len(data))
            if not block:
                break
            data.extend(block)
            if b"\n" in block:
                return bytes(data)
        raise ValueError("Eksik mesaj")

    def fingerprint(self):
        return self.conn.get_peer_certificate(as_cryptography=True).fingerprint(hashes.SHA256()).hex()[:32]


@contextmanager
def channel(ctx, sock, server=False):
    conn = SSL.Connection(ctx, sock)
    if server:
        conn.set_accept_state()
    else:
        conn.set_connect_state()
    stream = Channel(conn, sock)
    try:
        stream.run(conn.do_handshake)
        yield stream
    except SSL.Error as exc:
        raise ConnectionError() from exc
    finally:
        try:
            conn.shutdown()
        except SSL.Error:
            pass
