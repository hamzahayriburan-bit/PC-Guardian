import json
import re
import socket
import threading
import time

import remote

QUERY = b"PCGuardian-v9-discovery"
PREFIX = b"PCGuardian-v9-device:"


def valid(ip, code):
    try:
        return bool(remote.local(ip) and re.fullmatch("[0-9a-f]{32}", code))
    except (TypeError, ValueError):
        return False


class Beacon:
    def __init__(self, code, address=("", remote.PORT)):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(address)
        self.reply = PREFIX + code.encode()
        threading.Thread(target=self.listen, daemon=True).start()

    def listen(self):
        while True:
            try:
                msg, addr = self.sock.recvfrom(256)
                if msg == QUERY and remote.local(addr[0]):
                    self.sock.sendto(self.reply, addr)
            except OSError:
                if self.sock.fileno() == -1:
                    break

    def close(self):
        self.sock.close()


def find(address=("255.255.255.255", remote.PORT), duration=1.2):
    devices = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(QUERY, address)
        end = time.monotonic() + duration
        while time.monotonic() < end:
            sock.settimeout(max(.01, end-time.monotonic()))
            try:
                msg, (ip, port) = sock.recvfrom(256)
            except TimeoutError:
                break
            if port == address[1] and msg.startswith(PREFIX):
                code = msg[len(PREFIX):].decode("ascii", "replace")
                if valid(ip, code):
                    devices[code] = ip
    return devices


def load(folder):
    try:
        data = json.loads((folder/"paired.json").read_text())
        return {k:v for k,v in data.items() if valid(v,k)}
    except (OSError, ValueError, AttributeError):
        return {}


def save(folder, devices):
    folder.mkdir(exist_ok=True, parents=True)
    target = folder/"paired.json"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(devices))
    tmp.replace(target)
