from gameorbit.games.flappybird.audio import SoundManager, tone_wav
from gameorbit.games.flappybird.themes import THEMES, hex_to_rgb, resolve_colors


def test_resolve_colors_named_theme_wins():
    settings = {"theme": "night", "bg_color": "#123456"}
    assert resolve_colors(settings)["bg_color"] == THEMES["night"]["bg_color"]


def test_resolve_colors_custom_uses_individual_keys():
    settings = {"theme": "custom", "bg_color": "#111111", "pipe_color": "#222222"}
    colors = resolve_colors(settings)
    assert colors["bg_color"] == "#111111" and colors["pipe_color"] == "#222222"


def test_all_themes_complete():
    for name, palette in THEMES.items():
        assert set(palette) == {"bg_color", "ground_color", "pipe_color"}, name


def test_hex_to_rgb():
    assert hex_to_rgb("#70c5ce") == (112, 197, 206)


def test_sound_manager_gating():
    assert not SoundManager({"sound_enabled": False}).enabled()
    assert SoundManager({}).enabled()
    SoundManager({}).play("flap")  # no mixer -> silent no-op
    SoundManager({}).play("nonsense")
    assert tone_wav(440, 0.05)[:4] == b"RIFF"
