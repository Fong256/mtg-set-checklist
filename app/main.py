"""Application entry point: frameless floating window, tray icon, JS bridge."""

from __future__ import annotations

import ctypes
import json
import logging
import logging.handlers
import os
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

import clr  # type: ignore  # provided by pythonnet

import webview

from . import APP_ID, APP_NAME, __version__
from .backend import Backend, resource_root
from .server import LocalServer

log = logging.getLogger(__name__)

WINDOW_WIDTH = 440
WINDOW_HEIGHT = 800
WINDOW_RADIUS = 20
MUTEX_NAME = os.environ.get("MTG_CHECKLIST_MUTEX") or "Local\\MtgSetChecklist_SingleInstance_v1"

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
CORNER_COLORS = {"dark": "#0c0e16", "light": "#ebe7dc"}

gdi32.CreateRoundRectRgn.argtypes = [ctypes.c_int] * 6
gdi32.CreateRoundRectRgn.restype = wintypes.HRGN
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteObject.restype = wintypes.BOOL
user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
user32.SetWindowRgn.restype = ctypes.c_int

user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.ReleaseCapture.argtypes = []
user32.ReleaseCapture.restype = wintypes.BOOL
user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendMessageW.restype = ctypes.c_ssize_t
kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

SW_SHOW = 5
SW_RESTORE = 9
WM_NCLBUTTONDOWN = 0x00A1
HTCAPTION = 2
ERROR_ALREADY_EXISTS = 183


def setup_logging():
    data_dir = os.environ.get("APPDATA") or str(Path.home())
    base = Path(os.environ.get("MTG_CHECKLIST_DATA_DIR") or (Path(data_dir) / APP_ID))
    try:
        base.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            base / "app.log", maxBytes=400_000, backupCount=1, encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        root = logging.getLogger()
        root.setLevel(logging.DEBUG if os.environ.get("MTG_CHECKLIST_DEBUG") == "1" else logging.INFO)
        root.addHandler(handler)
    except Exception:  # noqa: BLE001
        pass


def acquire_single_instance():
    handle = kernel32.CreateMutexW(None, True, MUTEX_NAME)
    err = ctypes.get_last_error()
    if not handle:
        return None, False
    if err == ERROR_ALREADY_EXISTS:
        return handle, True
    return handle, False


def focus_existing_window() -> bool:
    for _ in range(25):
        hwnd = user32.FindWindowW(None, APP_NAME)
        if hwnd:
            user32.ShowWindow(hwnd, SW_RESTORE)
            user32.ShowWindow(hwnd, SW_SHOW)
            user32.SetForegroundWindow(hwnd)
            return True
        time.sleep(0.2)
    return False


def load_screen_info():
    """Return (working areas, primary working area) in logical pixels."""
    try:
        clr.AddReference("System.Windows.Forms")
        from System.Windows.Forms import Screen

        screens = list(Screen.AllScreens)
        areas = []
        primary = None
        for screen in screens:
            wa = screen.WorkingArea
            areas.append((int(wa.Left), int(wa.Top), int(wa.Right), int(wa.Bottom)))
            if screen.Primary:
                primary = (int(wa.Left), int(wa.Top), int(wa.Right), int(wa.Bottom))
        if primary is None and areas:
            primary = areas[0]
        return areas, primary
    except Exception:  # noqa: BLE001
        log.exception("Could not query screens")
        return [(0, 0, 1920, 1040)], (0, 0, 1920, 1040)


def initial_position(saved, areas, primary, h=WINDOW_HEIGHT):
    w = WINDOW_WIDTH

    def visible_enough(x, y):
        for left, top, right, bottom in areas:
            ox = min(x + w, right) - max(x, left)
            oy = min(y + h, bottom) - max(y, top)
            if ox >= 200 and oy >= 120:
                return True
        return False

    if isinstance(saved, dict):
        try:
            x, y = int(saved["x"]), int(saved["y"])
            if visible_enough(x, y):
                return x, y
        except (KeyError, TypeError, ValueError):
            pass
    left, top, right, bottom = primary
    x = max(left, right - w - 22)
    y = max(top, top + 44)
    return int(x), int(y)


def window_height_for(primary) -> int:
    left, top, right, bottom = primary
    available = bottom - top
    # Keep the floating panel usable on smaller logical screens (e.g. 1366x768).
    return int(max(650, min(WINDOW_HEIGHT, available - 84)))


def show_error_box(text: str):
    try:
        user32.MessageBoxW(None, text, APP_NAME, 0x10)
    except Exception:  # noqa: BLE001
        pass


def apply_native_window_shape(controller: "AppController", logical_w: int, logical_h: int, radius: int = WINDOW_RADIUS):
    """Force the outer size and clip the frameless window to a rounded rectangle."""
    window = controller.window
    if window is None or window.native is None:
        return

    def _setup():
        try:
            form = window.native
            try:
                scale = float(form._scale)
            except Exception:  # noqa: BLE001
                scale = 1.0
            from System.Drawing import Size

            want_w, want_h = int(round(logical_w * scale)), int(round(logical_h * scale))
            if int(form.Width) != want_w or int(form.Height) != want_h:
                form.Size = Size(want_w, want_h)
            w, h = int(form.Width), int(form.Height)
            hwnd = int(form.Handle.ToInt64())
            r = max(8, int(round(radius * scale)))
            hrgn = gdi32.CreateRoundRectRgn(0, 0, w + 1, h + 1, r * 2, r * 2)
            if not hrgn:
                log.warning("CreateRoundRectRgn failed")
                return
            if not user32.SetWindowRgn(hwnd, hrgn, True):
                gdi32.DeleteObject(hrgn)
                log.warning("SetWindowRgn failed")
                return
            log.info("Window shaped: %dx%d physical px, radius=%d", w, h, r)
        except Exception:  # noqa: BLE001
            log.exception("Could not shape the window")

    controller.invoke_ui(_setup)


class AppController:
    def __init__(self, backend: Backend):
        self.backend = backend
        self.window = None
        self.tray_icon = None
        self.tray_notified = False
        self.quitting = False

    # UI-thread helper --------------------------------------------------
    def invoke_ui(self, fn):
        form = self.window.native if self.window else None
        if form is None:
            return None
        from System import Action

        try:
            return form.Invoke(Action(fn))
        except Exception:  # noqa: BLE001
            log.exception("UI invoke failed")
            return None

    # pin / topmost ------------------------------------------------------
    def apply_topmost(self, pinned: bool):
        form = self.window.native if self.window else None
        if form is not None:
            form.TopMost = bool(pinned)

    def set_pinned(self, pinned: bool, push_js: bool = False):
        pinned = self.backend.set_pinned(bool(pinned))
        self.invoke_ui(lambda: self.apply_topmost(pinned))
        if push_js:
            self.push_js(f"window.__onPinned && window.__onPinned({json.dumps(pinned)})")
        return pinned

    def push_js(self, script: str):
        if not self.window:
            return
        try:
            self.window.evaluate_js(script)
        except Exception:  # noqa: BLE001
            log.debug("push_js failed", exc_info=True)

    # window actions -----------------------------------------------------
    def drag_window(self):
        form = self.window.native if self.window else None
        if form is None:
            return False

        def _drag():
            try:
                hwnd = int(form.Handle.ToInt64())
                log.debug("drag_window: enter native move loop hwnd=%s", hwnd)
                user32.ReleaseCapture()
                user32.SendMessageW(hwnd, WM_NCLBUTTONDOWN, HTCAPTION, 0)
                log.debug("drag_window: native move loop finished")
            except Exception:  # noqa: BLE001
                log.exception("drag failed")

        self.invoke_ui(_drag)
        return True

    def hide_to_tray(self):
        if self.tray_icon is None:
            # No tray available: fall back to a regular minimize.
            self.invoke_ui(lambda: setattr(self.window.native, "WindowState", 1))
            return False
        self.invoke_ui(lambda: self.window.native.Hide())
        if not self.tray_notified:
            self.tray_notified = True
            try:
                self.tray_icon.notify("清单已隐藏，点击托盘图标可重新打开。", APP_NAME)
            except Exception:  # noqa: BLE001
                log.debug("tray notify failed", exc_info=True)
        return True

    def show_window(self):
        form = self.window.native if self.window else None
        if form is None:
            return
        pinned = self.backend.get_pinned()

        def _show():
            try:
                hwnd = int(form.Handle.ToInt64())
                user32.ShowWindow(hwnd, SW_SHOW)
                from System.Windows.Forms import FormWindowState

                if form.WindowState == FormWindowState.Minimized:
                    form.WindowState = FormWindowState.Normal
                form.TopMost = pinned
                user32.ShowWindow(hwnd, SW_RESTORE)
                form.Activate()
                user32.SetForegroundWindow(hwnd)
            except Exception:  # noqa: BLE001
                log.exception("show_window failed")

        self.invoke_ui(_show)

    def quit(self):
        if self.quitting:
            return
        self.quitting = True
        log.info("Quit requested")
        try:
            if self.window:
                self.window.destroy()
        except Exception:  # noqa: BLE001
            log.exception("window.destroy failed")
            form = self.window.native if self.window else None
            if form is not None:
                self.invoke_ui(lambda: form.Close())


class Api:
    """Methods exposed to JavaScript as window.pywebview.api.*"""

    def __init__(self, backend: Backend, controller: AppController):
        self._backend = backend
        self._controller = controller

    def bootstrap(self):
        return self._backend.bootstrap()

    def save_checks(self, checks, pending=None, seq=0):
        return self._backend.save_checks(checks, pending, seq)

    def sync(self):
        return self._backend.sync_now()

    def set_pinned(self, pinned):
        return self._controller.set_pinned(bool(pinned), push_js=False)

    def set_theme(self, theme):
        self._backend.set_theme(str(theme))
        return True

    def set_excluded_types(self, types):
        return self._backend.set_excluded_types(types)

    def drag_window(self):
        return self._controller.drag_window()

    def hide_to_tray(self):
        return self._controller.hide_to_tray()

    def close_app(self):
        threading.Thread(target=self._controller.quit, daemon=True).start()
        return True

    def open_data_dir(self):
        try:
            os.startfile(str(self._backend.data_dir))
            return True
        except Exception:  # noqa: BLE001
            return False

    def open_external(self, url):
        if isinstance(url, str) and url in (
            "https://scryfall.com",
            "https://scryfall.com/sets",
            "https://mtgch.com",
            "https://mtgch.com/sets",
        ):
            try:
                os.startfile(url)
                return True
            except Exception:  # noqa: BLE001
                return False
        return False

    def log_client(self, message, level="error"):
        text = str(message)[:2000]
        if level == "warn":
            log.warning("JS: %s", text)
        else:
            log.error("JS: %s", text)
        return True

    def debug_window(self, action):
        """QA hook, only available when MTG_CHECKLIST_DEBUG=1."""
        if os.environ.get("MTG_CHECKLIST_DEBUG") != "1":
            return False
        if action == "show":
            self._controller.show_window()
            return True
        if action == "tray_pin":
            self._controller.set_pinned(not self._backend.get_pinned(), push_js=True)
            return True
        if action == "show_tray_notify":
            icon = self._controller.tray_icon
            if icon is not None:
                icon.notify("测试通知：清单已隐藏。", APP_NAME)
                return True
        return False


def start_tray(controller: AppController, icon_png: Path):
    try:
        import pystray
        from PIL import Image

        image = Image.open(icon_png).convert("RGBA")

        def on_show(icon, item):
            controller.show_window()

        def on_pin(icon, item):
            controller.set_pinned(not controller.backend.get_pinned(), push_js=True)

        def on_quit(icon, item):
            threading.Thread(target=controller.quit, daemon=True).start()

        menu = pystray.Menu(
            pystray.MenuItem("显示清单", on_show, default=True),
            pystray.MenuItem("始终置顶", on_pin, checked=lambda item: controller.backend.get_pinned()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出", on_quit),
        )
        icon = pystray.Icon("MtgSetChecklist", image, APP_NAME, menu)
        controller.tray_icon = icon
        icon.run_detached()
        log.info("Tray icon started")
    except Exception:  # noqa: BLE001
        log.exception("Tray icon unavailable")
        controller.tray_icon = None


def main():
    setup_logging()
    log.info("Starting %s v%s (frozen=%s)", APP_NAME, __version__, getattr(sys, "frozen", False))

    mutex_handle, already_running = acquire_single_instance()
    if already_running:
        log.info("Another instance is running; focusing it")
        focus_existing_window()
        if mutex_handle:
            kernel32.CloseHandle(mutex_handle)
        return 0

    backend = Backend()
    server = LocalServer(backend.web_dir, extra_icons_dir=backend.user_icons_dir)
    server.start()

    controller = AppController(backend)
    api = Api(backend, controller)
    icon_ico = backend.resource_root / "app" / "assets" / "app.ico"
    icon_png = backend.resource_root / "app" / "assets" / "app.png"

    areas, primary = load_screen_info()
    window_height = window_height_for(primary)
    x, y = initial_position(backend.state["settings"].get("window"), areas, primary, window_height)
    pinned = backend.get_pinned()
    theme = backend.state["settings"].get("theme", "dark")
    corner_color = CORNER_COLORS.get(theme, CORNER_COLORS["dark"])

    window = webview.create_window(
        APP_NAME,
        url=server.url,
        width=WINDOW_WIDTH,
        height=window_height,
        x=x,
        y=y,
        frameless=True,
        easy_drag=False,
        shadow=False,
        resizable=False,
        min_size=(WINDOW_WIDTH, window_height),
        on_top=pinned,
        transparent=False,
        background_color=corner_color,
        text_select=False,
        zoomable=False,
        draggable=False,
        js_api=api,
    )
    controller.window = window

    def on_moved(nx, ny):
        try:
            backend.schedule_window_position_save(int(nx), int(ny))
        except Exception:  # noqa: BLE001
            log.debug("position save failed", exc_info=True)

    window.events.moved += on_moved

    debug = os.environ.get("MTG_CHECKLIST_DEBUG") == "1"
    debug_port = os.environ.get("MTG_CHECKLIST_DEBUG_PORT")
    if debug:
        webview.settings["OPEN_DEVTOOLS_IN_DEBUG"] = False
        if debug_port and debug_port.isdigit():
            webview.settings["REMOTE_DEBUGGING_PORT"] = int(debug_port)

    def after_start():
        window.events.shown.wait(15)
        time.sleep(0.15)
        apply_native_window_shape(controller, WINDOW_WIDTH, window_height)
        start_tray(controller, icon_png)

    try:
        webview.start(
            after_start,
            storage_path=str(backend.data_dir / "webview"),
            private_mode=False,
            debug=debug,
            icon=str(icon_ico) if icon_ico.exists() else None,
        )
    except Exception as exc:  # noqa: BLE001
        log.exception("Fatal error in webview")
        show_error_box(f"{APP_NAME} 无法启动：\n{exc}\n\n请确认系统已安装 Microsoft Edge WebView2 运行时。")
        return 1
    finally:
        icon = controller.tray_icon
        if icon is not None:
            try:
                icon.stop()
            except Exception:  # noqa: BLE001
                pass
        server.stop()
        if mutex_handle:
            kernel32.CloseHandle(mutex_handle)
        log.info("Exited")
    return 0


if __name__ == "__main__":
    sys.exit(main())
