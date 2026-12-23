from gameorbit.games.pong.audio import SoundManager, tone_wav
from gameorbit.games.pong.themes import THEMES, hex_to_rgb, resolve_colors


def test_resolve_colors_named_theme_wins():
    settings = {"theme": "dark", "ball_color": "#123456"}
    assert resolve_colors(settings)["ball_color"] == THEMES["dark"]["ball_color"]


def test_resolve_colors_custom_uses_individual_keys():
    settings = {"theme": "custom", "ball_color": "#111111", "bg_color": "#222222"}
    colors = resolve_colors(settings)
    assert colors["ball_color"] == "#111111" and colors["bg_color"] == "#222222"


def test_all_themes_complete():
    for name, palette in THEMES.items():
        assert set(palette) == {"left_paddle_color", "right_paddle_color", "ball_color",
                                "bg_color", "court_color"}, name


def test_hex_to_rgb():
    assert hex_to_rgb("#38bdf8") == (56, 189, 248)


def test_sound_manager_gating():
    assert not SoundManager({"sound_enabled": False}).enabled()
    assert SoundManager({}).enabled()
    SoundManager({}).play("hit")  # no mixer -> silent no-op
    SoundManager({}).play("nonsense")
    assert tone_wav(440, 0.05)[:4] == b"RIFF"
