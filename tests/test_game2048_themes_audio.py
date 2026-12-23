from gameorbit.games.game2048.audio import SoundManager, tone_wav
from gameorbit.games.game2048.themes import (
    THEMES, TILE_PALETTES, hex_to_rgb, resolve_board_colors, tile_colors,
)


def test_resolve_board_colors_named_theme_wins():
    settings = {"theme": "dark", "board_bg_color": "#123456"}
    assert resolve_board_colors(settings)["bg_color"] == THEMES["dark"]["bg_color"]


def test_resolve_board_colors_custom_uses_individual_keys():
    settings = {"theme": "custom", "board_bg_color": "#111111", "grid_color": "#222222"}
    colors = resolve_board_colors(settings)
    assert colors["bg_color"] == "#111111" and colors["grid_color"] == "#222222"


def test_tile_palettes_complete():
    for name, palette in TILE_PALETTES.items():
        for value in (2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048):
            assert value in palette, (name, value)


def test_tile_colors_fallback_for_large_values():
    assert tile_colors(8192, "classic") == TILE_PALETTES["classic"][4096]
    assert tile_colors(2, "unknown-palette") == TILE_PALETTES["classic"][2]


def test_hex_to_rgb():
    assert hex_to_rgb("#faf8ef") == (250, 248, 239)


def test_sound_manager_gating():
    assert not SoundManager({"sound_enabled": False}).enabled()
    assert SoundManager({}).enabled()
    SoundManager({}).play("merge")  # no mixer -> silent no-op
    SoundManager({}).play("nonsense")
    assert tone_wav(440, 0.05)[:4] == b"RIFF"
