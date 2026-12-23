"""Synthesised sound effects for Flappy Bird — no audio files needed.

Tones are generated in memory and played via pygame-ce's mixer;
silently disabled when sound is off or the mixer cannot initialise
(headless dummy drivers).
"""

from __future__ import annotations

import math
import struct
import wave
from io import BytesIO


def tone_wav(frequency: float, duration: float, *, sample_rate: int = 22050,
             volume: float = 0.5, slide_to: float | None = None) -> bytes:
    n = max(1, int(sample_rate * duration))
    frames = bytearray()
    for i in range(n):
        t = i / sample_rate
        freq = frequency if slide_to is None else frequency + (slide_to - frequency) * (i / n)
        envelope = 1.0 - (i / n) * 0.6
        frames += struct.pack("<h", int(32767 * volume * envelope * math.sin(2 * math.pi * freq * t)))
    buffer = BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(bytes(frames))
    return buffer.getvalue()


class SoundManager:
    def __init__(self, settings: dict | None = None) -> None:
        self.settings = dict(settings or {})
        self._sounds: dict[str, object] = {}
        self._ready = False

    def configure(self, settings: dict) -> None:
        self.settings = dict(settings)

    def enabled(self) -> bool:
        return bool(self.settings.get("sound_enabled", True))

    def _load(self) -> bool:
        if self._ready:
            return True
        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            volume = max(0.0, min(1.0, float(self.settings.get("volume", 60)) / 100.0))
            self._sounds["flap"] = pygame.mixer.Sound(tone_wav(520, 0.09, slide_to=780, volume=volume))
            self._sounds["score"] = pygame.mixer.Sound(tone_wav(880, 0.12, slide_to=1180, volume=volume))
            self._sounds["hit"] = pygame.mixer.Sound(tone_wav(220, 0.3, slide_to=70, volume=volume))
            self._sounds["win"] = pygame.mixer.Sound(tone_wav(523, 0.4, slide_to=1046, volume=volume))
            self._ready = True
            return True
        except Exception:
            self._ready = False
            return False

    def play(self, kind: str) -> None:
        if not self.enabled() or kind not in {"flap", "score", "hit", "win"} or not self._load():
            return
        try:
            self._sounds[kind].play()
        except Exception:
            pass
