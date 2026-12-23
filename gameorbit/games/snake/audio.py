"""Synthesised sound effects for Snake — no audio files needed.

Tones are generated in memory (sine waves) and played through
pygame-ce's mixer. Everything is a no-op when audio is disabled or the
mixer cannot initialise (e.g. headless dummy drivers), so the game
never crashes over sound.
"""

from __future__ import annotations

import math
import struct
import wave
from io import BytesIO


def tone_wav(frequency: float, duration: float, *, sample_rate: int = 22050,
             volume: float = 0.5, slide_to: float | None = None) -> bytes:
    """Render a short mono WAV to bytes."""
    n = max(1, int(sample_rate * duration))
    frames = bytearray()
    for i in range(n):
        t = i / sample_rate
        freq = frequency if slide_to is None else frequency + (slide_to - frequency) * (i / n)
        envelope = 1.0 - (i / n) * 0.6
        sample = int(32767 * volume * envelope * math.sin(2 * math.pi * freq * t))
        frames += struct.pack("<h", sample)
    buffer = BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(bytes(frames))
    return buffer.getvalue()


class SoundManager:
    """Owns the pygame mixer lazily; safe to construct anywhere."""

    def __init__(self, settings: dict | None = None) -> None:
        self.settings = dict(settings or {})
        self._sounds: dict[str, object] = {}
        self._ready = False

    def configure(self, settings: dict) -> None:
        self.settings = dict(settings)
        if self._ready:
            try:
                import pygame
                pygame.mixer.music.set_volume(self._volume() / 100.0)
            except Exception:
                pass

    def _volume(self) -> float:
        try:
            return max(0.0, min(100.0, float(self.settings.get("volume", 60))))
        except (TypeError, ValueError):
            return 60.0

    _KIND_KEYS = {"food": "food_sound", "gameover": "gameover_sound"}

    def enabled(self, kind: str) -> bool:
        if not self.settings.get("sound_enabled", True):
            return False
        return bool(self.settings.get(self._KIND_KEYS.get(kind, kind), True))

    def _load(self) -> bool:
        if self._ready:
            return True
        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self._sounds["food"] = pygame.mixer.Sound(tone_wav(880, 0.09, slide_to=1320, volume=self._volume() / 100))
            self._sounds["game_over"] = pygame.mixer.Sound(tone_wav(320, 0.45, slide_to=90, volume=self._volume() / 100))
            self._ready = True
            return True
        except Exception:
            self._ready = False
            return False

    def play(self, kind: str) -> None:
        if not self.enabled(kind):
            return
        if not self._load():
            return
        try:
            self._sounds[kind].play()
        except Exception:
            pass

    def start_music(self) -> None:
        if not self.settings.get("music_enabled", False) or not self._load():
            return
        try:
            import pygame
            if pygame.mixer.music.get_busy():
                return
            pygame.mixer.music.set_volume(self._volume() / 100.0)
            # 2-second arpeggio loop, generated once.
            data = b"".join(tone_wav(f, 0.5, volume=0.25) for f in (262, 330, 392, 523))
            pygame.mixer.music.load(BytesIO(data))
            pygame.mixer.music.play(-1)
        except Exception:
            pass

    def stop_music(self) -> None:
        try:
            import pygame
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
        except Exception:
            pass
