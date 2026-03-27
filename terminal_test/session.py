from __future__ import annotations

from collections.abc import Sequence
import os
from pathlib import Path
import pty
import select
import signal
import subprocess
import sys
import termios
import threading
import time
import tty
import uuid

from .transcript import TranscriptWriter


DEFAULT_TRANSCRIPT_DIR_NAME = ".terminal_sessions"


def default_transcript_dir(base_dir: Path | None = None) -> Path:
    root = base_dir or Path.cwd()
    return root / DEFAULT_TRANSCRIPT_DIR_NAME


def create_session_paths(transcript_dir: Path) -> tuple[str, Path]:
    session_id = uuid.uuid4().hex
    transcript_dir.mkdir(parents=True, exist_ok=True)
    transcript_path = transcript_dir / f"{session_id}.jsonl"
    latest_path = transcript_dir / "latest_session.txt"
    latest_path.write_text(session_id, encoding="utf-8")
    return session_id, transcript_path


def resolve_transcript_path(transcript_dir: Path, session_id: str | None = None) -> Path:
    resolved_session_id = session_id
    if not resolved_session_id:
        latest_path = transcript_dir / "latest_session.txt"
        if not latest_path.exists():
            raise FileNotFoundError("No latest session recorded.")
        resolved_session_id = latest_path.read_text(encoding="utf-8").strip()
    transcript_path = transcript_dir / f"{resolved_session_id}.jsonl"
    if not transcript_path.exists():
        raise FileNotFoundError(f"Transcript not found for session '{resolved_session_id}'.")
    return transcript_path


class TerminalSession:
    def __init__(self, command: Sequence[str], transcript_dir: Path):
        if not command:
            raise ValueError("Command must be non-empty.")
        self.command = [str(part) for part in command]
        self.transcript_dir = transcript_dir
        self.session_id, self.transcript_path = create_session_paths(transcript_dir)
        self.writer = TranscriptWriter(self.transcript_path, self.session_id)
        self._output_stop = threading.Event()

    def run_interactive(self) -> int:
        master_fd, slave_fd = pty.openpty()
        process = subprocess.Popen(
            self.command,
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            close_fds=True,
            start_new_session=True,
        )
        os.close(slave_fd)
        self.writer.append("session_started", command=self.command, mode="interactive", pid=process.pid)
        output_thread = threading.Thread(
            target=self._pump_output,
            args=(master_fd,),
            kwargs={"echo_to_stdout": True},
            daemon=True,
        )
        output_thread.start()

        stdin_fd = sys.stdin.fileno()
        old_tty_settings = None
        if os.isatty(stdin_fd):
            old_tty_settings = termios.tcgetattr(stdin_fd)
            tty.setraw(stdin_fd)

        input_buffer = bytearray()
        exit_code = 0
        try:
            while True:
                if process.poll() is not None:
                    break
                read_ready, _, _ = select.select([stdin_fd], [], [], 0.05)
                if not read_ready:
                    continue
                data = os.read(stdin_fd, 1024)
                if not data:
                    break
                os.write(master_fd, data)
                self._record_user_bytes(data, input_buffer)
        except KeyboardInterrupt:
            try:
                os.killpg(process.pid, signal.SIGINT)
            except ProcessLookupError:
                pass
        finally:
            if old_tty_settings is not None:
                termios.tcsetattr(stdin_fd, termios.TCSADRAIN, old_tty_settings)
            if input_buffer:
                self._flush_input_buffer(input_buffer)
            exit_code = process.wait()
            time.sleep(0.05)
            self._output_stop.set()
            try:
                os.close(master_fd)
            except OSError:
                pass
            output_thread.join(timeout=1.0)
            self._write_terminal_event(exit_code)
        return exit_code

    def run_scripted(self, scripted_inputs: Sequence[str], *, settle_sec: float = 0.05) -> int:
        master_fd, slave_fd = pty.openpty()
        process = subprocess.Popen(
            self.command,
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            close_fds=True,
            start_new_session=True,
        )
        os.close(slave_fd)
        self.writer.append("session_started", command=self.command, mode="scripted", pid=process.pid)
        output_thread = threading.Thread(
            target=self._pump_output,
            args=(master_fd,),
            kwargs={"echo_to_stdout": False},
            daemon=True,
        )
        output_thread.start()

        for item in scripted_inputs:
            payload = item if item.endswith("\n") else f"{item}\n"
            encoded = payload.encode("utf-8")
            os.write(master_fd, encoded)
            self.writer.append("user_input", text=item.rstrip("\n"), raw=payload)
            time.sleep(settle_sec)

        exit_code = process.wait()
        time.sleep(settle_sec)
        self._output_stop.set()
        try:
            os.close(master_fd)
        except OSError:
            pass
        output_thread.join(timeout=1.0)
        self._write_terminal_event(exit_code)
        return exit_code

    def _pump_output(self, master_fd: int, *, echo_to_stdout: bool) -> None:
        while not self._output_stop.is_set():
            try:
                ready, _, _ = select.select([master_fd], [], [], 0.05)
            except (OSError, ValueError):
                break
            if not ready:
                continue
            try:
                chunk = os.read(master_fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            text = chunk.decode("utf-8", errors="replace")
            self.writer.append("output", text=text)
            if echo_to_stdout:
                sys.stdout.buffer.write(chunk)
                sys.stdout.buffer.flush()

    def _record_user_bytes(self, data: bytes, input_buffer: bytearray) -> None:
        for byte_value in data:
            if byte_value in (3,):
                continue
            if byte_value in (8, 127):
                if input_buffer:
                    input_buffer.pop()
                continue
            if byte_value in (10, 13):
                self._flush_input_buffer(input_buffer)
                continue
            if byte_value == 27:
                continue
            input_buffer.append(byte_value)

    def _flush_input_buffer(self, input_buffer: bytearray) -> None:
        text = input_buffer.decode("utf-8", errors="replace")
        self.writer.append("user_input", text=text, raw=text)
        input_buffer.clear()

    def _write_terminal_event(self, exit_code: int) -> None:
        if exit_code == 0:
            self.writer.append("session_completed", exit_code=exit_code)
            return
        self.writer.append("session_failed", exit_code=exit_code)
