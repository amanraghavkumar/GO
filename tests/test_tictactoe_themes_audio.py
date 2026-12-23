from gameorbit.games.tictactoe.audio import SoundManager, tone_wav
from gameorbit.games.tictactoe.themes import THEMES, hex_to_rgb, resolve_colors


def test_resolve_colors_named_theme_wins():
    settings = {"theme": "dark", "x_color": "#123456", "bg_color": "#abcdef"}
    colors = resolve_colors(settings)
    assert colors["x_color"] == THEMES["dark"]["x_color"]
    assert colors["bg_color"] == THEMES["dark"]["bg_color"]


def test_resolve_colors_custom_uses_individual_keys():
    settings = {"theme": "custom", "x_color": "#111111", "o_color": "#222222"}
    colors = resolve_colors(settings)
    assert colors["x_color"] == "#111111" and colors["o_color"] == "#222222"


def test_all_themes_complete():
    for name, palette in THEMES.items():
        assert set(palette) == {"x_color", "o_color", "bg_color", "grid_color",
                                "border_color", "highlight_color"}, name


def test_hex_to_rgb():
    assert hex_to_rgb("#38bdf8") == (56, 189, 248)


def test_sound_manager_gating():
    assert not SoundManager({"sound_enabled": False}).enabled()
    assert SoundManager({}).enabled()
    mgr = SoundManager({"sound_enabled": True})
    mgr.play("move")  # no-op without a mixer, must not crash
    mgr.play("nonsense")
    assert tone_wav(440, 0.05)[:4] == b"RIFF"
