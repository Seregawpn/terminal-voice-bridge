from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path

from .action_runtime import TerminalActionRuntime, parse_assistant_decision
from .audio_capture import AudioCaptureController
from .config import ChatConfig, VoiceConfig
from .hotkey import CtrlNHotkey
from .prompts import build_chat_messages
from .session import create_session_paths
from .transcript import TranscriptWriter


class VoiceChatSession:
    def __init__(
        self,
        *,
        chat_config: ChatConfig,
        voice_config: VoiceConfig,
        transcript_dir: Path,
        chat_provider,
        transcriber,
        audio_capture: AudioCaptureController | None = None,
        playback_fn=None,
        action_runtime: TerminalActionRuntime | None = None,
    ) -> None:
        self.chat_config = chat_config
        self.voice_config = voice_config
        self.chat_provider = chat_provider
        self.transcriber = transcriber
        self.audio_capture = audio_capture or AudioCaptureController()
        self.playback_fn = playback_fn or self._playback_with_say
        self.action_runtime = action_runtime or TerminalActionRuntime(
            cleanup_provider=chat_provider,
            cleanup_config=chat_config,
        )
        self.session_id, self.transcript_path = create_session_paths(transcript_dir)
        self.writer = TranscriptWriter(self.transcript_path, self.session_id)
        self.history: list[dict[str, str]] = []
        self._transition_lock = threading.Lock()
        self._processing = False
        self._stop_requested = threading.Event()

    def run_hotkey_loop(self) -> int:
        self.writer.append(
            "session_started",
            mode="voice_chat",
            provider=self.chat_config.provider,
            model=self.chat_config.model,
            stt_model=self.voice_config.stt_model,
            hotkey="ctrl+n",
        )
        hotkey = CtrlNHotkey(self._toggle_recording)
        hotkey.start()
        print("[terminal-test] voice-chat ready. Press Ctrl-N to start/stop recording. Ctrl-C to exit.", flush=True)
        try:
            while not self._stop_requested.is_set():
                time.sleep(0.1)
        except KeyboardInterrupt:
            print("\n[terminal-test] stopping voice-chat", flush=True)
        finally:
            if self.audio_capture.is_recording:
                wav_bytes = self.audio_capture.stop()
                if wav_bytes:
                    self._process_audio_bytes(wav_bytes)
            hotkey.stop()
            self.writer.append("session_completed", mode="voice_chat")
        return 0

    def _toggle_recording(self) -> None:
        with self._transition_lock:
            if self._processing:
                return
            self._processing = True
        try:
            self.writer.append("hotkey_pressed", combo="ctrl+n")
            if not self.audio_capture.is_recording:
                self.audio_capture.start()
                print("You> [recording...]", flush=True)
                return
            wav_bytes = self.audio_capture.stop()
        except Exception as exc:
            self.writer.append("session_failed", error=str(exc))
            print(f"[terminal-test] voice error: {exc}", flush=True)
            return
        finally:
            with self._transition_lock:
                self._processing = False
        if wav_bytes:
            self._process_audio_bytes(wav_bytes)

    def _process_audio_bytes(self, wav_bytes: bytes) -> None:
        try:
            self.writer.append("audio_captured", bytes=len(wav_bytes))
            transcript = self.transcriber.transcribe_wav(wav_bytes)
            self.writer.append("transcription_completed", text=transcript)
            self.writer.append("user_input", text=transcript, raw=transcript)
            messages = build_chat_messages(
                history=self.history,
                user_text=transcript,
                config=self.chat_config,
            )
            reply = self.chat_provider.generate_reply(messages, self.chat_config)
            decision = parse_assistant_decision(reply)
            execution = self.action_runtime.execute(decision)
            self.history.append({"role": "user", "content": transcript})
            self.history.append({"role": "assistant", "content": execution.spoken_text})
            if decision.command:
                self.writer.append(
                    "assistant_action",
                    raw=decision.raw_text,
                    command=decision.command,
                    args=decision.args or {},
                )
                self.writer.append(
                    "action_result",
                    command=decision.command,
                    success=execution.success,
                    message=execution.result.message if execution.result else execution.spoken_text,
                )
            self.writer.append("assistant_output", text=execution.spoken_text)
            print(f"User> {transcript}", flush=True)
            print(f"Assistant> {execution.spoken_text}", flush=True)
            if self.voice_config.playback_enabled:
                self.playback_fn(execution.spoken_text, self.voice_config)
                self.writer.append("playback_completed", provider="system_say")
        except Exception as exc:
            self.writer.append("session_failed", error=str(exc))
            print(f"[terminal-test] processing error: {exc}", flush=True)

    @staticmethod
    def _playback_with_say(text: str, voice_config: VoiceConfig) -> None:
        subprocess.run(
            ["say", "-v", voice_config.playback_voice, text],
            check=False,
            capture_output=True,
            text=True,
        )
