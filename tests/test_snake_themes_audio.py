import pytest

from gameorbit.games.snake.audio import SoundManager, tone_wav
from gameorbit.games.snake.themes import THEMES, hex_to_rgb, resolve_colors


def test_resolve_colors_named_theme_wins():
    settings = {"theme": "neon_cyberpunk", "bg_color": "#000000", "snake_body_color": "#123456"}
    colors = resolve_colors(settings)
    assert colors["bg_color"] == THEMES["neon_cyberpunk"]["bg_color"]
    assert colors["snake_body_color"] == "#00e5ff"


def test_resolve_colors_custom_uses_individual_keys():
    settings = {"theme": "custom", "bg_color": "#abcdef", "snake_body_color": "#112233"}
    colors = resolve_colors(settings)
    assert colors["bg_color"] == "#abcdef"
    assert colors["snake_body_color"] == "#112233"


def test_all_themes_have_complete_palettes():
    for name, palette in THEMES.items():
        assert set(palette) == {"bg_color", "snake_body_color", "snake_head_color",
                                "food_color", "grid_color", "border_color"}, name


def test_hex_to_rgb():
    assert hex_to_rgb("#ff8000") == (255, 128, 0)
    with pytest.raises(ValueError):
        hex_to_rgb("red")


def test_tone_wav_is_valid_wav():
    data = tone_wav(440, 0.1)
    assert data[:4] == b"RIFF" and len(data) > 44


def test_sound_manager_gating_without_mixer():
    mgr = SoundManager({"sound_enabled": False, "food_sound": True})
    assert not mgr.enabled("food")
    mgr.play("food")  # disabled -> no-op, no crash
    mgr2 = SoundManager({"sound_enabled": True, "food_sound": False, "volume": 200})
    assert not mgr2.enabled("food")
    assert mgr2._volume() == 100.0  # clamped
