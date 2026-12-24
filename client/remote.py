"""Local network management. Only the UI thread modifies usage."""
import hashlib
import hmac
import ipaddress
import json
import os
import queue
import socket
import socketserver
import transport
import threading
import time
from datetime import datetime, timedelta, timezone

PORT = 47836


def derive(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600000).hex()


def setup(folder, password):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ec
    if len(password) < 12 or len(password.encode()) > 256:
        raise ValueError("En az 12 karakter, en fazla 256 bayt girin.")
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "PC Guardian")])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=1825))
            .sign(key, hashes.SHA256()))
    pem = key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption())
    (folder / "device.pem").write_bytes(pem + cert.public_bytes(ser.Encoding.PEM))
    salt = os.urandom(16).hex()
    data = dict(salt=salt, verifier=derive(password, salt),
                code=cert.fingerprint(hashes.SHA256()).hex()[:32])
    (folder / "remote.json").write_text(json.dumps(data))


def local(ip):
    return any(ipaddress.ip_address(ip) in ipaddress.ip_network(net)
               for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8"))


def receive(sock):
    data = json.loads(sock.line())
    if not isinstance(data, dict):
        raise ValueError()
    return data


def send(sock, data):
    sock.sendall(json.dumps(data).encode() + b"\n")


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        server = self.server
        self.request.settimeout(4)
        try:
            with transport.channel(server.context, self.request, server=True) as conn:
                req = receive(conn)
                if time.monotonic() < server.retry:
                    send(conn, {"error": "Biraz bekleyip tekrar deneyin."})
                    return
                password = req.get("password")
                if not isinstance(password, str) or len(password.encode()) > 256:
                    return
                if not hmac.compare_digest(derive(password, server.auth["salt"]), server.auth["verifier"]):
                    server.retry = time.monotonic() + 3
                    send(conn, {"error": "Şifre yanlış."})
                    return
                params = {"reply":req["reply"]} if req.get("reply") else {}
                send(conn, server.apply_command(req.get("action"), req.get("minutes"), **params))
        except (OSError, ValueError, RecursionError):
            return


class Server(socketserver.TCPServer):
    def __init__(self, folder, apply_command, address=("0.0.0.0", PORT)):
        self.apply_command = apply_command
        self.retry = 0
        self.auth = json.loads((folder / "remote.json").read_text())
        self.context = transport.context(server=True)
        self.context.use_certificate_file(str(folder / "device.pem"))
        self.context.use_privatekey_file(str(folder / "device.pem"))
        super().__init__(address, Handler)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def verify_request(self, request, client_address):
        return local(client_address[0])


def request(host, code, password, action, minutes=0, port=PORT, reply=""):
    if not local(host):
        raise ValueError("Yerel IPv4 adresini girin.")
    context = transport.context()
    with socket.create_connection((host, port), timeout=6) as sock:
        with transport.channel(context, sock) as conn:
            actual = conn.fingerprint()
            if not hmac.compare_digest(actual.encode(), code.strip().lower().encode()):
                raise ValueError("Cihaz kodu eşleşmedi.")
            send(conn, dict(password=password, action=action, minutes=minutes, reply=reply))
            result = receive(conn)
            if "error" in result:
                raise ValueError(result["error"])
            return result


class Bridge:
    def __init__(self):
        self.pending = queue.Queue()

    def submit(self, action, minutes, **params):
        reply = queue.Queue()
        self.pending.put((time.monotonic()+2, action, minutes, params, reply))
        try:
            return reply.get(timeout=3)
        except queue.Empty:
            return {"error": "Yanıt alınamadı. Durumu yenileyin."}

    def poll(self, tracker):
        while not self.pending.empty():
            deadline, action, minutes, params, reply = self.pending.get_nowait()
            if time.monotonic() > deadline:
                continue
            try:
                reply.put(tracker.command(action, minutes, **params))
            except (OSError, ValueError) as exc:
                reply.put({"error": str(exc)})
