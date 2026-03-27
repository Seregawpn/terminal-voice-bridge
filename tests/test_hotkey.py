from terminal_test.hotkey import CtrlNHotkey


class _FakeListener:
    def __init__(self, *, on_press, on_release) -> None:
        self.on_press = on_press
        self.on_release = on_release
        self.started = False
        self.stopped = False

    def canonical(self, key):
        return key

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True


def test_ctrl_n_hotkey_uses_listener_wrapper(monkeypatch) -> None:
    callbacks: list[str] = []
    listeners: list[_FakeListener] = []
    events: list[tuple[str, str]] = []

    def _fake_listener(*, on_press, on_release):
        listener = _FakeListener(on_press=on_press, on_release=on_release)
        listeners.append(listener)
        return listener

    class _FakeHotKey:
        @staticmethod
        def parse(_text: str):
            return []

        def __init__(self, _keys, callback) -> None:
            self._callback = callback

        def press(self, key) -> None:
            events.append(("press", key))
            if key == "n":
                self._callback()

        def release(self, key) -> None:
            events.append(("release", key))

    monkeypatch.setattr("terminal_test.hotkey.keyboard.HotKey", _FakeHotKey)
    monkeypatch.setattr("terminal_test.hotkey.keyboard.Listener", _fake_listener)

    hotkey = CtrlNHotkey(lambda: callbacks.append("fired"))
    hotkey.start()

    listener = listeners[0]
    listener.on_press("<ctrl>")
    listener.on_press("n")
    listener.on_release("n")
    listener.on_release("<ctrl>")
    hotkey.stop()

    assert callbacks == ["fired"]
    assert events == [("press", "<ctrl>"), ("press", "n"), ("release", "n"), ("release", "<ctrl>")]
    assert listener.started is True
    assert listener.stopped is True
