"""Local relay between the Gemini Chrome extension, Claude Code and Rocket League.

Listens on 127.0.0.1:8765 only. Stdlib only (Pillow is used if present).
The spawned Claude runs with --permission-mode dontAsk: anything that is not
already allowed is denied. Permission checks are never bypassed.
"""
import base64
import ctypes
import glob
import io
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from ctypes import wintypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = r"D:\ranked mode\rl-local-ranked"
SHOTS = os.path.join(ROOT, "logs", "screenshots")
LOG_FILE = os.path.join(ROOT, "logs", "bridge.log")
HOST, PORT = "127.0.0.1", 8765
MAX_HOPS = 6
CLAUDE_TIMEOUT_S = 1800
MAX_BODY = 1_000_000
CREATE_NO_WINDOW = 0x08000000

log = logging.getLogger("bridge")

# ---------------------------------------------------------------- Win32

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def _sig(dll, name, restype, *argtypes):
    fn = getattr(dll, name)
    fn.restype, fn.argtypes = restype, list(argtypes)


_sig(user32, "SendInput", wintypes.UINT, wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
_sig(user32, "EnumWindows", wintypes.BOOL, WNDENUMPROC, wintypes.LPARAM)
_sig(user32, "IsWindowVisible", wintypes.BOOL, wintypes.HWND)
_sig(user32, "IsIconic", wintypes.BOOL, wintypes.HWND)
_sig(user32, "ShowWindow", wintypes.BOOL, wintypes.HWND, ctypes.c_int)
_sig(user32, "GetWindowThreadProcessId", wintypes.DWORD, wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
_sig(user32, "GetForegroundWindow", wintypes.HWND)
_sig(user32, "SetForegroundWindow", wintypes.BOOL, wintypes.HWND)
_sig(user32, "BringWindowToTop", wintypes.BOOL, wintypes.HWND)
_sig(user32, "AttachThreadInput", wintypes.BOOL, wintypes.DWORD, wintypes.DWORD, wintypes.BOOL)
_sig(user32, "GetClientRect", wintypes.BOOL, wintypes.HWND, ctypes.POINTER(wintypes.RECT))
_sig(user32, "ClientToScreen", wintypes.BOOL, wintypes.HWND, ctypes.POINTER(wintypes.POINT))
_sig(user32, "SetCursorPos", wintypes.BOOL, ctypes.c_int, ctypes.c_int)
_sig(user32, "WindowFromPoint", wintypes.HWND, wintypes.POINT)
_sig(user32, "GetAncestor", wintypes.HWND, wintypes.HWND, wintypes.UINT)
_sig(user32, "MapVirtualKeyExW", wintypes.UINT, wintypes.UINT, wintypes.UINT, wintypes.HANDLE)
_sig(kernel32, "OpenProcess", wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
_sig(kernel32, "CloseHandle", wintypes.BOOL, wintypes.HANDLE)
_sig(kernel32, "GetCurrentThreadId", wintypes.DWORD)
_sig(kernel32, "QueryFullProcessImageNameW", wintypes.BOOL, wintypes.HANDLE, wintypes.DWORD,
     wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))

try:  # physical pixels, so client coordinates and screenshots agree
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except (AttributeError, OSError):
    user32.SetProcessDPIAware()

KEYS = {"TAB": 0x09, "ESC": 0x1B, "ENTER": 0x0D, "SPACE": 0x20, "UP": 0x26, "DOWN": 0x28,
        "LEFT": 0x25, "RIGHT": 0x27, "F2": 0x71, "F6": 0x75}
EXTENDED = {"UP", "DOWN", "LEFT", "RIGHT"}
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_SCANCODE = 0x1, 0x2, 0x8
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x2, 0x4
NOT_FOCUSED = "RocketLeague.exe window not focused"


class FocusError(Exception):
    pass


def _exe_of(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = kernel32.OpenProcess(0x1000, False, pid.value)  # QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(buf))
        if not kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return ""
        return os.path.basename(buf.value).lower()
    finally:
        kernel32.CloseHandle(handle)


def client_rect(hwnd):
    """(left, top, width, height) of the client area in screen pixels."""
    rect, origin = wintypes.RECT(), wintypes.POINT(0, 0)
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)) or not user32.ClientToScreen(hwnd, ctypes.byref(origin)):
        raise FocusError(NOT_FOCUSED)
    return origin.x, origin.y, rect.right, rect.bottom


def find_rl_window():
    found = []

    def visit(hwnd, _):
        if user32.IsWindowVisible(hwnd) and _exe_of(hwnd) == "rocketleague.exe":
            rect = wintypes.RECT()
            user32.GetClientRect(hwnd, ctypes.byref(rect))
            found.append((rect.right * rect.bottom, hwnd))
        return True

    user32.EnumWindows(WNDENUMPROC(visit), 0)
    return max(found, key=lambda item: item[0])[1] if found else None


def require_focus(hwnd):
    if user32.GetForegroundWindow() != hwnd or _exe_of(hwnd) != "rocketleague.exe":
        raise FocusError(NOT_FOCUSED)


def focus_window(hwnd):
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        time.sleep(0.4)
    if user32.GetForegroundWindow() != hwnd:
        mine = kernel32.GetCurrentThreadId()
        other = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
        attached = bool(other) and other != mine and user32.AttachThreadInput(mine, other, True)
        try:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(mine, other, False)
        time.sleep(0.4)
    require_focus(hwnd)


def _send(item):
    if user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(INPUT)) != 1:
        raise FocusError(f"SendInput failed (win32 error {ctypes.get_last_error()})")


def _key_event(scan, flags):
    item = INPUT(type=1)
    item.u.ki = KEYBDINPUT(0, scan, flags, 0, 0)
    _send(item)


def _mouse_event(flags):
    item = INPUT(type=0)
    item.u.mi = MOUSEINPUT(0, 0, 0, flags, 0, 0)
    _send(item)


def press_key(hwnd, name, hold_ms):
    scan = user32.MapVirtualKeyExW(KEYS[name], 0, None)
    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_EXTENDEDKEY if name in EXTENDED else 0)
    require_focus(hwnd)
    _key_event(scan, flags)
    try:
        time.sleep(hold_ms / 1000)
    finally:
        _key_event(scan, flags | KEYEVENTF_KEYUP)  # always release


def click(hwnd, x, y):
    require_focus(hwnd)
    left, top, width, height = client_rect(hwnd)
    point = wintypes.POINT(left + min(int(x * width), width - 1), top + min(int(y * height), height - 1))

    def check_target():
        require_focus(hwnd)
        under = user32.WindowFromPoint(point)
        if not under or user32.GetAncestor(under, 2) != hwnd:  # GA_ROOT: nothing covers the point
            raise FocusError(NOT_FOCUSED)

    check_target()
    if not user32.SetCursorPos(point.x, point.y):
        raise FocusError("SetCursorPos failed")
    time.sleep(0.03)
    check_target()
    _mouse_event(MOUSEEVENTF_LEFTDOWN)
    try:
        time.sleep(0.05)
    finally:
        _mouse_event(MOUSEEVENTF_LEFTUP)


def _number(value, low, high, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ValueError(f"{what} must be a number in {low}..{high}")
    return value


def parse_actions(body):
    """Validate the whole sequence before anything is sent."""
    actions = body.get("actions")
    if not isinstance(actions, list) or not 1 <= len(actions) <= 20:
        raise ValueError("actions must be a list of 1..20 items")
    parsed, total_ms = [], 0
    for action in actions:
        kind = action.get("type") if isinstance(action, dict) else None
        if kind == "click":
            parsed.append(("click", _number(action.get("x"), 0, 1, "x"), _number(action.get("y"), 0, 1, "y")))
            total_ms += 100
        elif kind == "key":
            name = str(action.get("key", "")).upper()
            if name not in KEYS:
                raise ValueError(f"unsupported key {name!r}")
            hold = _number(action.get("hold_ms", 60), 0, 3000, "hold_ms")
            parsed.append(("key", name, hold))
            total_ms += hold
        elif kind == "wait":
            ms = _number(action.get("ms"), 0, 10000, "ms")
            parsed.append(("wait", ms))
            total_ms += ms
        else:
            raise ValueError(f"unsupported action type {kind!r}")
    after = _number(body.get("capture_after_ms", 800), 0, 10000, "capture_after_ms")
    # Chrome drops a service-worker request that takes 30 s.
    if total_ms + after > 20000:
        raise ValueError("sequence is longer than 20 s")
    return parsed, after


input_lock = threading.Lock()


def capture_game(hwnd):
    """Capture the game picture (same frame as the click coordinates).

    The capture takes a while, so the shot is thrown away if the window moved or
    lost focus meanwhile: it could show something other than the game.
    """
    for _ in range(3):
        require_focus(hwnd)
        rect = client_rect(hwnd)
        shot = capture(rect)
        if shot is None:
            return None
        if client_rect(hwnd) == rect and user32.GetForegroundWindow() == hwnd:
            return shot
        os.remove(shot)
        time.sleep(0.5)
    raise FocusError("RocketLeague.exe window moved or lost focus during the screenshot")


def run_rl_input(body):
    actions, after_ms = parse_actions(body)
    with input_lock:
        lines = []
        try:
            hwnd = find_rl_window()
            if not hwnd:
                raise FocusError(NOT_FOCUSED)
            focus_window(hwnd)
            for action in actions:
                if action[0] == "click":
                    click(hwnd, action[1], action[2])
                elif action[0] == "key":
                    press_key(hwnd, action[1], action[2])
                else:
                    time.sleep(action[1] / 1000)
                lines.append(" ".join(str(part) for part in action))
            time.sleep(after_ms / 1000)
            shot = capture_game(hwnd)
        except FocusError as exc:
            return {"ok": False, "error": str(exc), "log": "\n".join(lines)}
        return {"ok": True, "log": "\n".join(lines), "images": encode_images([shot] if shot else [])}


# ---------------------------------------------------------------- screenshots

PS_CAPTURE = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Drawing, System.Windows.Forms
Add-Type -Namespace W -Name U -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetProcessDPIAware();'
[W.U]::SetProcessDPIAware() | Out-Null
if ($env:BRIDGE_RECT) { $p = $env:BRIDGE_RECT.Split(','); $r = New-Object Drawing.Rectangle ([int]$p[0]), ([int]$p[1]), ([int]$p[2]), ([int]$p[3]) }
else { $r = [Windows.Forms.Screen]::PrimaryScreen.Bounds }
$full = New-Object Drawing.Bitmap $r.Width, $r.Height
$g = [Drawing.Graphics]::FromImage($full); $g.CopyFromScreen($r.Location, [Drawing.Point]::Empty, $r.Size); $g.Dispose()
$out = $full
if ($full.Width -gt 1280) { $out = New-Object Drawing.Bitmap $full, 1280, ([int]($full.Height * 1280 / $full.Width)) }
$codec = [Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object MimeType -eq 'image/jpeg'
$ep = New-Object Drawing.Imaging.EncoderParameters 1
$ep.Param[0] = New-Object Drawing.Imaging.EncoderParameter ([Drawing.Imaging.Encoder]::Quality), ([long]80)
$out.Save($env:BRIDGE_OUT, $codec, $ep)
"""


def capture(rect=None):
    """Save a JPEG of `rect` (or the primary screen) and return its path, or None."""
    os.makedirs(SHOTS, exist_ok=True)
    path = os.path.join(SHOTS, f"bridge_live_{int(time.time() * 1000)}.jpg")
    env = dict(os.environ, BRIDGE_OUT=path, BRIDGE_RECT=",".join(map(str, rect)) if rect else "")
    encoded = base64.b64encode(PS_CAPTURE.encode("utf-16-le")).decode()
    try:
        done = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                              env=env, capture_output=True, timeout=30, creationflags=CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired) as exc:
        log.error("screenshot failed: %s", exc)
        return None
    if done.returncode or not os.path.isfile(path):
        log.error("screenshot failed (%s): %s", done.returncode, done.stderr.decode(errors="replace")[:800])
        return None
    return path


def encode_images(paths):
    images = []
    for path in paths:
        try:
            name = os.path.basename(path)
            mime = "image/png" if path.lower().endswith(".png") else "image/jpeg"
            try:
                from PIL import Image
                with Image.open(path) as img:
                    if img.width > 1280:
                        img = img.resize((1280, round(img.height * 1280 / img.width)))
                    buf = io.BytesIO()
                    img.convert("RGB").save(buf, "JPEG", quality=80)
                data, mime = buf.getvalue(), "image/jpeg"
                name = os.path.splitext(name)[0] + ".jpg"
            except ImportError:
                with open(path, "rb") as handle:
                    data = handle.read()
            images.append({"name": name, "mime": mime, "b64": base64.b64encode(data).decode()})
        except OSError as exc:
            log.error("could not read %s: %s", path, exc)
    return images


def newest_screenshots(since, limit=3):
    files = [f for ext in ("*.png", "*.jpg") for f in glob.glob(os.path.join(SHOTS, ext))]
    fresh = [f for f in files if os.path.getmtime(f) >= since]
    return sorted(fresh, key=os.path.getmtime, reverse=True)[:limit]


# ---------------------------------------------------------------- Claude jobs

jobs = {}
state = {"hops": 0, "session_id": None, "running": False}
state_lock = threading.Lock()


def find_claude():
    explicit = os.environ.get("BRIDGE_CLAUDE_EXE") or shutil.which("claude")
    if explicit:
        return explicit
    # The desktop app's bundled CLI. The folder changes with every update.
    pattern = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Claude-Data", "*", "claude-code", "*", "*", "claude.exe")

    def version(path):
        return [int(n) for n in re.findall(r"\d+", path.split(os.sep)[-3])], os.path.getmtime(path)

    found = glob.glob(pattern)
    return max(found, key=version) if found else None


def claude_env():
    env = dict(os.environ)
    inside_session = "CLAUDECODE" in env
    env.pop("CLAUDECODE", None)
    if inside_session:  # started from inside a Claude session: do not reuse its credentials
        for key in list(env):
            if key.upper().startswith(("CLAUDE", "ANTHROPIC")):
                del env[key]
    return env


def run_claude(prompt, session_id):
    """Return (text, session_id)."""
    exe = find_claude()
    if not exe:
        return "BRIDGE ERROR: claude CLI not found", session_id
    cmd = [exe, "-p", "--permission-mode", "dontAsk", "--strict-mcp-config",
           "--output-format", "json", "--max-turns", "25"]
    if session_id:
        cmd += ["--resume", session_id]
    # The prompt goes through stdin so that its text can never be parsed as a CLI flag.
    done = subprocess.run(cmd, input=prompt, cwd=ROOT, env=claude_env(), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=CLAUDE_TIMEOUT_S,
                          creationflags=CREATE_NO_WINDOW)
    try:
        data = json.loads(done.stdout)
        text = data.get("result") or f"(no result text; subtype={data.get('subtype')})"
        if data.get("is_error"):
            return "CLAUDE ERROR: " + text, session_id
        return text, data.get("session_id") or session_id
    except (json.JSONDecodeError, AttributeError):
        return f"BRIDGE ERROR: claude exit {done.returncode}: {(done.stderr or done.stdout)[-1500:]}", session_id


def job_thread(job_id, prompt, capture_screen):
    job = jobs[job_id]
    try:
        text, state["session_id"] = run_claude(prompt, state["session_id"])
        if capture_screen:
            capture()
        images = encode_images(newest_screenshots(job["start"]))
    except Exception as exc:  # the job must always finish
        log.exception("job %s failed", job_id)
        text, images = f"BRIDGE ERROR: {exc!r}", []
    state["running"] = False
    job.update(result=text, images=images, done=True)
    log.info("job %s done, %d images: %s", job_id, len(images), text[:300].replace("\n", " "))


def start_job(body):
    prompt = body.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        return 400, {"error": "prompt is required"}
    with state_lock:
        if state["running"]:
            return 409, {"error": "a job is already running"}
        if state["hops"] >= MAX_HOPS:
            return 429, {"error": f"hop limit {MAX_HOPS} reached; restart the bridge to reset", "stop": True}
        state["hops"] += 1
        state["running"] = True
        hop = state["hops"]
    job_id = uuid.uuid4().hex
    jobs[job_id] = {"done": False, "start": time.time(), "hops": hop}
    log.info("job %s started, hop %d: %s", job_id, hop, prompt[:300].replace("\n", " "))
    threading.Thread(target=job_thread, args=(job_id, prompt, bool(body.get("capture_screen"))), daemon=True).start()
    return 200, {"job_id": job_id}


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        log.info("%s %s", self.address_string(), fmt % args)

    def reply(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def trusted(self):
        """Block ordinary web pages (cross-site requests, DNS rebinding)."""
        origin = self.headers.get("Origin")
        port = self.server.server_address[1]
        ok = self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}") and (
            origin is None or origin.startswith("chrome-extension://"))
        if not ok:
            log.warning("rejected Host=%r Origin=%r", self.headers.get("Host"), origin)
            self.reply(403, {"error": "forbidden"})
        return ok

    def do_GET(self):
        if not self.trusted():
            return
        if self.path == "/health":
            return self.reply(200, {"ok": True, "hops": state["hops"], "max_hops": MAX_HOPS})
        job = jobs.get(self.path[len("/status/"):]) if self.path.startswith("/status/") else None
        if not job:
            return self.reply(404, {"error": "unknown job or path"})
        if not job["done"]:
            return self.reply(200, {"done": False})
        self.reply(200, {"done": True, "result": job["result"], "images": job["images"],
                         "hops": job["hops"], "stop": job["hops"] >= MAX_HOPS})

    def do_POST(self):
        if not self.trusted():
            return
        content_type = self.headers.get("Content-Type", "").split(";")[0]
        if content_type != "application/json" or self.headers.get("X-Bridge") != "1":
            return self.reply(403, {"error": "forbidden"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= MAX_BODY:
                raise ValueError("bad body size")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("body must be an object")
            if self.path == "/start":
                return self.reply(*start_job(body))
            if self.path == "/rl_input":
                log.info("rl_input %s", json.dumps(body)[:500])
                result = run_rl_input(body)
                log.info("rl_input ok=%s %s", result["ok"], result.get("error", ""))
                return self.reply(200, result)
            self.reply(404, {"error": "not found"})
        except ValueError as exc:
            log.warning("bad request: %s", exc)
            self.reply(400, {"ok": False, "error": str(exc)})
        except Exception as exc:
            log.exception("request failed")
            self.reply(500, {"ok": False, "error": repr(exc)})


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # on Windows reuse would let a second bridge share the port


def main():
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    logging.basicConfig(filename=LOG_FILE, level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(message)s")
    try:
        server = Server((HOST, PORT), Handler)
    except OSError as exc:
        log.error("cannot listen on %s:%d: %s", HOST, PORT, exc)
        raise SystemExit(f"cannot listen on {HOST}:{PORT}: {exc}")
    log.info("listening on %s:%d pid=%d claude=%s", HOST, PORT, os.getpid(), find_claude())
    if ctypes.windll.shell32.IsUserAnAdmin():
        log.warning("running as administrator: spawned Claude would be too. Start the bridge normally.")
    server.serve_forever()


if __name__ == "__main__":
    main()
