"""Click-through timer positioned relative to the focused game window."""
import ctypes
from ctypes import wintypes
from pathlib import PureWindowsPath
import sys

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from .theme import mono
from .widgets import time_text


POE2_EXECUTABLES = {
    'pathofexile.exe', 'pathofexilesteam.exe', 'pathofexileepic.exe',
    'pathofexile_x64.exe', 'pathofexile_x64steam.exe',
    'pathofexile_x64epic.exe', 'pathofexile2.exe', 'pathofexile2_x64.exe',
    'pathofexile2steam.exe', 'pathofexile2_x64steam.exe',
    'pathofexile2epic.exe', 'pathofexile2_x64epic.exe',
}


class MonitorInfo(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('monitor', wintypes.RECT), ('work', wintypes.RECT),
                ('flags', wintypes.DWORD), ('device', wintypes.WCHAR * 32)]


class FocusedGame:
    def __init__(self):
        self.user = self.kernel = None
        self.identity = None
        self.is_game = False
        if sys.platform != 'win32':
            return
        self.user = ctypes.WinDLL('user32', use_last_error=True)
        self.kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        self.user.GetForegroundWindow.restype = wintypes.HWND
        self.user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.user.IsIconic.argtypes = [wintypes.HWND]
        self.user.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        self.user.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
        self.user.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        self.user.MonitorFromWindow.restype = wintypes.HMONITOR
        self.user.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MonitorInfo)]
        self.kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self.kernel.OpenProcess.restype = wintypes.HANDLE
        self.kernel.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        self.kernel.CloseHandle.argtypes = [wintypes.HANDLE]

    def matches_process(self, pid):
        process = self.kernel.OpenProcess(0x1000, False, pid)
        if not process:
            return False
        try:
            path = ctypes.create_unicode_buffer(32768)
            length = wintypes.DWORD(len(path))
            return (bool(self.kernel.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(length)))
                    and PureWindowsPath(path.value).name.casefold() in POE2_EXECUTABLES)
        finally:
            self.kernel.CloseHandle(process)

    def rect(self):
        window = self.user.GetForegroundWindow() if self.user else None
        if not window or self.user.IsIconic(window):
            return None
        title = ctypes.create_unicode_buffer(256)
        self.user.GetWindowTextW(window, title, len(title))
        if title.value.strip().casefold() not in ('path of exile 2', 'path of exile ii'):
            return None
        pid = wintypes.DWORD()
        self.user.GetWindowThreadProcessId(window, ctypes.byref(pid))
        identity = (window, pid.value)
        if identity != self.identity:
            self.identity = identity
            self.is_game = self.matches_process(pid.value)
        if not self.is_game:
            return None
        client = wintypes.RECT()
        origin = wintypes.POINT()
        monitor = MonitorInfo(size=ctypes.sizeof(MonitorInfo))
        handle = self.user.MonitorFromWindow(window, 2)
        if not (self.user.GetClientRect(window, ctypes.byref(client))
                and self.user.ClientToScreen(window, ctypes.byref(origin))
                and self.user.GetMonitorInfoW(handle, ctypes.byref(monitor))):
            return None
        screen = next((s for s in QGuiApplication.screens() if s.name() == monitor.device),
                      QGuiApplication.primaryScreen())
        if screen is None:
            return None
        scale = screen.devicePixelRatio()
        top_left = screen.geometry().topLeft() + QPoint(
            round((origin.x - monitor.monitor.left) / scale),
            round((origin.y - monitor.monitor.top) / scale))
        return QRect(top_left.x(), top_left.y(), round(client.right / scale), round(client.bottom / scale))


class TimerOverlay(QWidget):
    moved = Signal(QPoint)

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.display = QLabel('00:00:00')
        self.display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.display.setFont(mono(15))
        self.display.setStyleSheet('color: white; background: rgba(18, 19, 22, 185);'
                                   ' border-radius: 7px; padding: 5px 13px;')
        self.display.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.warning = QLabel()
        self.warning.setTextFormat(Qt.TextFormat.PlainText)
        self.warning.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.warning.setStyleSheet('color: #F7C56D; background: rgba(51, 38, 22, 225);'
                                   ' border-radius: 7px; padding: 4px 9px;')
        self.warning.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout = QVBoxLayout(self)
        layout.setSpacing(3)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.display)
        layout.addWidget(self.warning)
        self.warning.hide()
        self.setFixedSize(layout.sizeHint())
        self.bounds = QRect()
        self.offset = QPoint(24, 24)
        self.drag_origin = None
        self.set_locked(True)

    def set_locked(self, locked):
        flag = Qt.WindowType.WindowTransparentForInput
        if bool(self.windowFlags() & flag) != locked:
            self.setWindowFlag(flag, locked)
        self.setCursor(Qt.CursorShape.ArrowCursor if locked else Qt.CursorShape.SizeAllCursor)
        self.drag_origin = None

    def place(self):
        x = max(0, min(self.offset.x(), self.bounds.width() - self.width()))
        y = max(0, min(self.offset.y(), self.bounds.height() - self.height()))
        self.move(self.bounds.topLeft() + QPoint(x, y))

    def update_timer(self, bounds, elapsed, warning=''):
        if not bounds or elapsed is None:
            self.drag_origin = None
            self.hide()
            return
        self.bounds = bounds
        self.display.setText(time_text(elapsed, hours=True))
        if self.warning.text() != warning:
            self.warning.setText(warning)
            self.warning.setVisible(bool(warning))
            self.setFixedSize(self.layout().sizeHint())
        self.place()
        if not self.isVisible():
            self.show()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_origin = event.globalPosition().toPoint() - self.pos()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.drag_origin is not None:
            self.offset = event.globalPosition().toPoint() - self.drag_origin - self.bounds.topLeft()
            self.place()
            event.accept()

    def mouseReleaseEvent(self, event):
        if self.drag_origin is not None and event.button() == Qt.MouseButton.LeftButton:
            self.drag_origin = None
            self.offset = self.pos() - self.bounds.topLeft()
            self.moved.emit(self.offset)
            event.accept()
