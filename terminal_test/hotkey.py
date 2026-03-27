from __future__ import annotations

from pynput import keyboard


class CtrlNHotkey:
    def __init__(self, callback) -> None:
        self._callback = callback
        self._hotkey = keyboard.HotKey(keyboard.HotKey.parse("<ctrl>+n"), self._callback)
        self._listener = keyboard.Listener(
            on_press=self._for_canonical(self._hotkey.press),
            on_release=self._for_canonical(self._hotkey.release),
        )

    def _for_canonical(self, handler):
        return lambda key: handler(self._listener.canonical(key))

    def start(self) -> None:
        self._listener.start()

    def stop(self) -> None:
        self._listener.stop()
