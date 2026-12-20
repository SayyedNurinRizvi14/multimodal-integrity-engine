"""Speech-to-text for video submissions.

Uses faster-whisper (CTranslate2 build of OpenAI Whisper) when it is
installed, otherwise the reference ``openai-whisper`` package. Audio is
decoded straight from the MP4 with PyAV, so no system ffmpeg is needed.
"""
from __future__ import annotations

import logging
from typing import List, Optional

import numpy as np

from .config import Config
from .models import Segment

log = logging.getLogger(__name__)


class AsrUnavailable(RuntimeError):
    pass


class NoAudioTrack(RuntimeError):
    pass


def load_audio(path: str, sr: int = 16000) -> np.ndarray:
    """Decode the first audio stream of a media file to mono float32 PCM."""
    try:
        import av  # PyAV ships with faster-whisper
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise AsrUnavailable("PyAV is not installed (pip install av)") from exc

    container = av.open(path)
    try:
        streams = [s for s in container.streams if s.type == "audio"]
        if not streams:
            raise NoAudioTrack("file has no audio track")
        resampler = av.AudioResampler(format="s16", layout="mono", rate=sr)
        pieces = []
        for frame in container.decode(streams[0]):
            for out in resampler.resample(frame):
                pieces.append(out.to_ndarray().reshape(-1))
        for out in resampler.resample(None):  # flush
            pieces.append(out.to_ndarray().reshape(-1))
    finally:
        container.close()
    if not pieces:
        return np.zeros(0, dtype=np.float32)
    return (np.concatenate(pieces).astype(np.float32) / 32768.0)


def rms(audio: np.ndarray) -> float:
    if audio.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.square(audio))))


class SpeechRecognizer:
    """Lazy wrapper so the model is loaded once and only if a video exists."""

    def __init__(self, cfg: Config):
        self.cfg = cfg
        self._backend: Optional[str] = None
        self._model = None

    @property
    def backend(self) -> str:
        self._load()
        return self._backend or "none"

    def _load(self) -> None:
        if self._backend is not None:
            return
        try:
            from faster_whisper import WhisperModel
            self._model = WhisperModel(self.cfg.asr_model, device="cpu", compute_type="int8")
            self._backend = f"faster-whisper/{self.cfg.asr_model}"
            return
        except Exception as exc:  # noqa: BLE001 - any failure means "try next"
            log.info("faster-whisper unavailable (%s); trying openai-whisper", exc)
        try:
            import whisper
            self._model = whisper.load_model(self.cfg.asr_model)
            self._backend = f"openai-whisper/{self.cfg.asr_model}"
            return
        except Exception as exc:  # noqa: BLE001
            log.warning("No speech recognition model could be loaded: %s", exc)
            self._backend = "none"

    def transcribe(self, audio: np.ndarray) -> List[Segment]:
        self._load()
        if self._backend == "none":
            raise AsrUnavailable("no Whisper backend installed or model download failed")
        if self._backend.startswith("faster-whisper"):
            segments, _info = self._model.transcribe(
                audio,
                language=self.cfg.asr_language,
                vad_filter=True,          # skip silence: prevents hallucinated text
                beam_size=5,
                condition_on_previous_text=False,
            )
            return [Segment(s.text.strip(), start=float(s.start), end=float(s.end))
                    for s in segments if s.text.strip()]
        result = self._model.transcribe(audio, language=self.cfg.asr_language, fp16=False)
        return [Segment(s["text"].strip(), start=float(s["start"]), end=float(s["end"]))
                for s in result.get("segments", []) if s["text"].strip()]
