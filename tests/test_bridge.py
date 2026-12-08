"""Bridge tests. SendInput is replaced in every test, so nothing reaches the game."""
import base64
import ctypes
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

import pytest

if sys.platform != "win32":
    pytest.skip("Windows only", allow_module_level=True)

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import gemini_claude_bridge as bridge  # noqa: E402


@pytest.fixture(autouse=True)
def no_real_input(monkeypatch):
    def forbidden(*_):
        raise AssertionError("a test tried to send real input")

    monkeypatch.setattr(bridge, "_send", forbidden)
    bridge.jobs.clear()
    bridge.state.update(hops=0, session_id=None, running=False)


@pytest.fixture
def url():
    server = bridge.Server(("127.0.0.1", 0), bridge.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def call(url, body=None, headers=None):
    if body is not None:
        headers = {"Content-Type": "application/json", "X-Bridge": "1", **(headers or {})}
        body = json.dumps(body).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, headers or {}), timeout=40) as res:
            return res.status, json.load(res)
    except urllib.error.HTTPError as err:
        return err.code, json.load(err)


def wait_job(url, job_id):
    for _ in range(200):
        data = call(f"{url}/status/{job_id}")[1]
        if data["done"]:
            return data
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def test_input_struct_size():
    assert ctypes.sizeof(bridge.INPUT) == 40


def test_health(url):
    assert call(url + "/health") == (200, {"ok": True, "hops": 0, "max_hops": 6})


def test_web_pages_are_rejected(url):
    assert call(url + "/health", headers={"Origin": "https://evil.example"})[0] == 403
    assert call(url + "/health", headers={"Host": "evil.example"})[0] == 403
    assert call(url + "/start", {"prompt": "x"}, {"Content-Type": "text/plain"})[0] == 403
    assert call(url + "/start", {"prompt": "x"}, {"X-Bridge": "0"})[0] == 403
    assert bridge.state["hops"] == 0


def test_rl_input_refuses_without_game(url, monkeypatch):
    monkeypatch.setattr(bridge, "find_rl_window", lambda: None)
    status, data = call(url + "/rl_input", {"actions": [{"type": "key", "key": "TAB"}]})
    assert status == 200
    assert data["ok"] is False and data["error"] == "RocketLeague.exe window not focused"
    assert bridge.state["hops"] == 0


def test_rl_input_refuses_when_focus_fails(monkeypatch):
    monkeypatch.setattr(bridge, "find_rl_window", lambda: 0x7FFF0001)  # not a real window
    result = bridge.run_rl_input({"actions": [{"type": "click", "x": 0.5, "y": 0.5}]})
    assert result["ok"] is False and result["error"] == bridge.NOT_FOCUSED


def test_screenshot_is_discarded_if_the_window_moves(tmp_path, monkeypatch):
    rects = iter(range(100))
    shot = tmp_path / "shot.jpg"

    def fake_capture(_rect):
        shot.write_bytes(b"x")
        return str(shot)

    monkeypatch.setattr(bridge, "require_focus", lambda hwnd: None)
    monkeypatch.setattr(bridge, "client_rect", lambda hwnd: (next(rects), 0, 10, 10))
    monkeypatch.setattr(bridge, "capture", fake_capture)
    monkeypatch.setattr(bridge.time, "sleep", lambda s: None)
    with pytest.raises(bridge.FocusError):
        bridge.capture_game(1)
    assert not shot.exists()


@pytest.mark.parametrize("actions", [
    [],
    [{"type": "key", "key": "A"}],
    [{"type": "click", "x": 1.5, "y": 0}],
    [{"type": "type", "text": "hi"}],
    [{"type": "wait", "ms": 10000}, {"type": "wait", "ms": 10000}],
])
def test_bad_actions_are_rejected_before_anything_runs(url, actions):
    assert call(url + "/rl_input", {"actions": actions})[0] == 400


def test_jobs_resume_session_and_stop_after_six_hops(url, monkeypatch):
    calls = []

    def fake(prompt, session_id):
        calls.append(session_id)
        return "answer to " + prompt, "sess-1"

    monkeypatch.setattr(bridge, "run_claude", fake)
    for hop in range(1, 7):
        status, data = call(url + "/start", {"prompt": f"q{hop}"})
        assert status == 200
        done = wait_job(url, data["job_id"])
        assert done["result"] == f"answer to q{hop}" and done["hops"] == hop
        assert done["stop"] is (hop == 6)
    assert calls == [None] + ["sess-1"] * 5
    assert call(url + "/start", {"prompt": "again"})[0] == 429


def test_claude_command_line_and_environment(monkeypatch):
    seen = {}

    def fake_run(cmd, **kwargs):
        seen.update(cmd=cmd, **kwargs)
        return bridge.subprocess.CompletedProcess(cmd, 0, json.dumps({"result": "ok", "session_id": "s2"}), "")

    monkeypatch.setattr(bridge, "find_claude", lambda: "claude.exe")
    monkeypatch.setattr(bridge.subprocess, "run", fake_run)
    monkeypatch.setenv("CLAUDECODE", "1")
    assert bridge.run_claude("--dangerously-skip-permissions", "s1") == ("ok", "s2")
    cmd = seen["cmd"]
    assert cmd[cmd.index("--permission-mode") + 1] == "dontAsk"
    assert cmd[cmd.index("--resume") + 1] == "s1"
    assert cmd[cmd.index("--max-turns") + 1] == "25"
    assert "--dangerously-skip-permissions" not in cmd  # prompt goes through stdin
    assert seen["input"] == "--dangerously-skip-permissions"
    assert seen["cwd"] == bridge.ROOT and "CLAUDECODE" not in seen["env"]


def test_only_new_screenshots_are_attached(tmp_path, monkeypatch):
    monkeypatch.setattr(bridge, "SHOTS", str(tmp_path))
    for index, name in enumerate(["old.png", "a.png", "b.jpg", "c.png", "d.jpg", "note.txt"]):
        (tmp_path / name).write_bytes(b"x")
        os.utime(tmp_path / name, (1000 + index, 1000 + index))
    names = [os.path.basename(p) for p in bridge.newest_screenshots(1001)]
    assert names == ["d.jpg", "c.png", "b.jpg"]


def test_screen_capture_and_encoding(tmp_path, monkeypatch):
    monkeypatch.setattr(bridge, "SHOTS", str(tmp_path))
    path = bridge.capture((0, 0, 1920, 1080))
    assert path, "capture failed"
    [image] = bridge.encode_images([path])
    assert image["mime"] == "image/jpeg"
    assert base64.b64decode(image["b64"])[:3] == b"\xff\xd8\xff"
