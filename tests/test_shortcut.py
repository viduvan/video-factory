import http.server, json, os, shlex, signal, subprocess, sys, threading, time, urllib.request
from pathlib import Path
import pytest
from vf.ui import find, shortcut


def serve(body: bytes):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(body)

        def log_message(self, *a): pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def test_second_start_finds_the_running_studio(tmp_path):
    s = serve(json.dumps({"projects": str(tmp_path.resolve())}).encode()); p = s.server_port
    assert find.port(p, tmp_path) == (p, True)
    got, running = find.port(p, tmp_path / "khac"); assert got != p and not running           # VF Studio của thư mục khác
    s.shutdown(); s.server_close()


@pytest.mark.parametrize("body", [b"hello", b"[1]", b'{"a": 1}'])
def test_port_taken_by_another_program(tmp_path, body):
    s = serve(body); got, running = find.port(s.server_port, tmp_path); s.shutdown(); s.server_close()
    assert got > s.server_port and not running


def test_icon_files(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share")); (tmp_path / "Desktop").mkdir(); monkeypatch.setattr(shortcut, "desktop_dir", lambda: tmp_path / "Desktop")
    F = shortcut.install(); assert shortcut.install() == F and [f.parent.name for f in F] == ["applications", "Desktop"] and all(os.access(f, os.X_OK) for f in F)
    L = dict(l.split("=", 1) for l in F[0].read_text().splitlines() if "=" in l); script, py = shlex.split(L["Exec"])
    assert os.access(script, os.X_OK) and py == sys.executable and Path(L["Icon"]).is_file() and L["Terminal"] == "true"
    assert shortcut._quote('a b"$%') == '"a b\\\\"\\\\$%%"'


def test_closing_the_terminal_stops_cleanly(tmp_path):
    s = serve(b""); port = s.server_port; s.shutdown(); s.server_close()
    p = subprocess.Popen([sys.executable, "-m", "vf.cli", "ui", "--port", str(port), "--projects", str(tmp_path), "--no-browser"], env={**os.environ, "VF_VOICE_ENGINE": "dummy"}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        assert find.wait(port, 30)
        r = urllib.request.Request(f"http://127.0.0.1:{port}/api/voices/try", data=json.dumps({"voice": "co_san:A", "text": "a"}).encode(), headers={"X-VF": "1", "Content-Type": "application/json"}); urllib.request.urlopen(r).read()
        time.sleep(.3); p.send_signal(signal.SIGHUP); p.wait(15)
        assert {j["status"] for j in json.loads((tmp_path / "_studio/viec.json").read_text())} <= {"ngat", "xong"}
        assert subprocess.run(["pgrep", "-f", f"vf.ui.worker {tmp_path}"], capture_output=True).returncode == 1
    finally:
        p.kill()
