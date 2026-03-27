from __future__ import annotations

import base64
import json
import uuid
from urllib import error, request


class OpenAITranscriber:
    def __init__(self, *, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    def transcribe_wav(self, wav_bytes: bytes) -> str:
        if not wav_bytes:
            raise ValueError("No audio captured.")
        boundary = f"----terminaltest{uuid.uuid4().hex}"
        body = self._build_multipart(wav_bytes, boundary)
        req = request.Request(
            "https://api.openai.com/v1/audio/transcriptions",
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": f"multipart/form-data; boundary={boundary}",
            },
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=90) as response:
                raw = response.read().decode("utf-8")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"OpenAI STT HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"OpenAI STT request failed: {exc.reason}") from exc
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError("OpenAI STT returned invalid JSON.") from exc
        text = str(payload.get("text") or "").strip()
        if not text:
            raise RuntimeError("OpenAI STT returned empty transcription.")
        return text

    def _build_multipart(self, wav_bytes: bytes, boundary: str) -> bytes:
        chunks: list[bytes] = []

        def add_field(name: str, value: str) -> None:
            chunks.extend(
                [
                    f"--{boundary}\r\n".encode(),
                    f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
                    value.encode(),
                    b"\r\n",
                ]
            )

        add_field("model", self.model)
        chunks.extend(
            [
                f"--{boundary}\r\n".encode(),
                b'Content-Disposition: form-data; name="file"; filename="speech.wav"\r\n',
                b"Content-Type: audio/wav\r\n\r\n",
                wav_bytes,
                b"\r\n",
                f"--{boundary}--\r\n".encode(),
            ]
        )
        return b"".join(chunks)


class GeminiTranscriber:
    def __init__(self, *, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model

    def transcribe_wav(self, wav_bytes: bytes) -> str:
        if not wav_bytes:
            raise ValueError("No audio captured.")
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": "Generate a transcript of the speech. Return only the transcript text."},
                        {
                            "inlineData": {
                                "mimeType": "audio/wav",
                                "data": base64.b64encode(wav_bytes).decode("ascii"),
                            }
                        },
                    ]
                }
            ]
        }
        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=90) as response:
                raw = response.read().decode("utf-8")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Gemini STT HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"Gemini STT request failed: {exc.reason}") from exc
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError("Gemini STT returned invalid JSON.") from exc
        text = self._parse_text(parsed)
        if not text:
            raise RuntimeError("Gemini STT returned empty transcription.")
        return text

    @staticmethod
    def _parse_text(payload: dict) -> str:
        candidates = payload.get("candidates") or []
        if not candidates:
            return ""
        content = candidates[0].get("content") or {}
        parts = content.get("parts") or []
        texts = [str(part.get("text") or "").strip() for part in parts if part.get("text")]
        return "\n".join([item for item in texts if item]).strip()
