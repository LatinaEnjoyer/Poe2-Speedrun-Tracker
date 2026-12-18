"""Native Windows global shortcuts. No keyboard events are sent."""
import ctypes
from ctypes import wintypes
import sys

from PySide6.QtCore import QAbstractNativeEventFilter

MODIFIERS = {'Alt': 1, 'Ctrl': 2, 'Shift': 4, 'Win': 8}
KEYS = {f'F{i}': 0x6F + i for i in range(1, 25)}
KEYS.update({letter: ord(letter) for letter in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'})
KEYS.update(SPACE=0x20, HOME=0x24, END=0x23, INSERT=0x2D, DELETE=0x2E,
            PAGEUP=0x21, PAGEDOWN=0x22)


def shortcut(text):
    parts = [part.strip() for part in text.split('+')]
    modifiers = [part.title() for part in parts[:-1]]
    key = KEYS.get(parts[-1].upper())
    if not key or any(part not in MODIFIERS for part in modifiers) or len(set(modifiers)) != len(modifiers):
        raise ValueError('Use F1–F24 or a letter, digit, or navigation key with optional modifiers.')
    if not modifiers and not parts[-1].upper().startswith('F'):
        raise ValueError('Use a modifier with letter, digit, and navigation keys.')
    return sum(MODIFIERS[part] for part in modifiers) | 0x4000, key


class Hotkeys(QAbstractNativeEventFilter):
    def __init__(self, app, invoke):
        super().__init__()
        self.app = app
        self.invoke = invoke
        self.actions = {}
        self.user32 = ctypes.WinDLL('user32', use_last_error=True) if sys.platform == 'win32' else None
        if self.user32:
            self.user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
            self.user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
            app.installNativeEventFilter(self)

    def clear(self):
        for identifier in self.actions:
            self.user32.UnregisterHotKey(None, identifier)
        self.actions.clear()

    def register(self, settings):
        self.clear()
        if self.user32 is None:
            return ['Global hotkeys require Windows.']
        errors = []
        for identifier, (action, text) in enumerate(settings.items(), 1):
            if not text.strip():
                continue
            try:
                modifiers, key = shortcut(text)
                if self.user32.RegisterHotKey(None, identifier, modifiers, key):
                    self.actions[identifier] = action
                else:
                    code = ctypes.get_last_error()
                    reason = {5: 'Windows denied access', 1409: 'already registered'}.get(code, f'Windows error {code}')
                    errors.append(f'{text} · {action} · {reason}')
            except ValueError as error:
                errors.append(f'{action} · {error}')
        return errors

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) in (b'windows_generic_MSG', b'windows_dispatcher_MSG'):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == 0x0312 and msg.wParam in self.actions:
                from PySide6.QtCore import QTimer
                action = self.actions[msg.wParam]
                QTimer.singleShot(0, lambda: self.invoke(action))
                return True, 0
        return False, 0
