"""Run a verified fresh bundle on a stable, installation-specific loopback origin."""
import errno
import hashlib
import hmac
import http.client
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import socket
import tempfile
import webbrowser

CHALLENGE = "/light-session/"


def read_session(path):
    if path.is_symlink():
        raise ValueError("The Light session file cannot be a symbolic link.")
    try:
        with path.open("rb") as stream:
            session = json.loads(stream.read(512))
    except FileNotFoundError:
        return None
    if (not isinstance(session, dict) or type(session.get("port")) is not int
            or not 1024 <= session["port"] <= 65535
            or not isinstance(session.get("key"), str)
            or not re.fullmatch("[0-9a-f]{64}", session["key"])):
        raise ValueError("The saved Light session file is invalid.")
    return session


def publish_session(path, session):
    # Publish a complete file without replacing another launcher's selected origin.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        staged = Path(tmp.name)
        try:
            tmp.write(json.dumps(session).encode())
            tmp.flush()
            os.fsync(tmp.fileno())
        except BaseException:
            tmp.close()
            staged.unlink()
            raise
    try:
        os.link(staged, path)
    finally:
        staged.unlink()


def signature(session, challenge):
    return hmac.digest(bytes.fromhex(session["key"]), challenge.encode(), "sha256").hex().encode()


def owns_listener(session, mode):
    challenge = secrets.token_hex(16)
    connection = http.client.HTTPConnection("127.0.0.1", session["port"], timeout=1.5)
    try:
        connection.request("GET", CHALLENGE + challenge)
        response = connection.getresponse()
        proof = signature(session, mode + ":" + challenge)
        return response.status == 200 and hmac.compare_digest(response.read(65), proof)
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def fresh(root, no_open, *, index=None):
    runtime = runpy.run_path(str(root / "server.py"))
    user_source = root / "data/user/source.json"
    user = user_source.is_file()
    mode = "user" if user else "sample"
    session_type = "preview.4:" + mode
    data = root / "data" / mode
    runtime["read_brain"](data / "brain.json")
    file_root = (Path(runtime["read_json"](user_source)["root"]).expanduser().resolve(strict=True)
                 if user else data / "files")
    if not file_root.is_dir():
        raise ValueError("The selected source directory is unavailable.")
    server_class = runtime["Server"]
    if os.name == "nt":
        # Windows SO_REUSEADDR would allow a second server to claim the saved address.
        class WindowsServer(server_class):
            allow_reuse_address = False

            def server_bind(self):
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                super().server_bind()

        server_class = WindowsServer

    state_path = root.parent / ".light-session.json"
    while True:
        session = read_session(state_path)
        try:
            server = server_class(("127.0.0.1", session["port"] if session else 0), data, file_root)
        except OSError as error:
            occupied = error.errno == errno.EADDRINUSE or getattr(error, "winerror", None) in (10013, 10048)
            if not occupied or not session:
                raise
            if not owns_listener(session, session_type):
                raise ValueError("The saved Light address is occupied. Close the previous Light session if you just changed data source, or retry once the address is free.") from None
            url = f"http://127.0.0.1:{session['port']}/"
            print(f"AI OS Light is already running: {url}", flush=True)
            if not no_open:
                webbrowser.open(url)
            return
        if session:
            break
        session = {"port": server.server_port, "key": secrets.token_hex(32)}
        try:
            publish_session(state_path, session)
        except FileExistsError:
            server.server_close()
            continue
        except BaseException:
            server.server_close()
            raise
        break

    namespace = b"'fresh-light-" + hashlib.sha256(session["key"].encode()).hexdigest()[:32].encode() + b":'+"

    class Handler(runtime["Handler"]):
        def do_GET(self):
            challenge = self.path.removeprefix(CHALLENGE)
            if self._host_ok() and self.path.startswith(CHALLENGE) and re.fullmatch("[0-9a-f]{32}", challenge):
                self._reply(200, signature(session, session_type + ":" + challenge))
                return
            if index is not None and self.path in {"/", "/index.html"} and self._host_ok():
                self._reply(200, index, "text/html; charset=utf-8")
                return
            super().do_GET()

        def _reply(self, status, body, content_type="text/plain; charset=utf-8", extra=None):
            if content_type.startswith("text/html") or "javascript" in content_type:
                body = body.replace(b"'fresh-light:'+", namespace)
            super()._reply(status, body, content_type, extra)

    server.RequestHandlerClass = Handler
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"AI OS dashboard, read-only {mode} mode: {url}", flush=True)
    print("Press Ctrl+C to stop.", flush=True)
    try:
        if not no_open:
            webbrowser.open(url)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
