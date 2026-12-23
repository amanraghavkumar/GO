from gameorbit.themes import ThemeManager


def test_favorites_toggle(prefs_manager):
    assert prefs_manager.toggle_favorite("demo") is True
    assert prefs_manager.is_favorite("demo")
    assert prefs_manager.toggle_favorite("demo") is False


def test_recently_played_most_recent_first_and_deduped(prefs_manager):
    prefs_manager.record_played("a")
    prefs_manager.record_played("b")
    prefs_manager.record_played("a")
    recent = prefs_manager.load().recently_played
    assert [r["game_id"] for r in recent] == ["a", "b"]


def test_preferences_persist(prefs_manager):
    prefs_manager.toggle_favorite("demo")
    from gameorbit.preferences import PreferencesManager
    assert PreferencesManager(prefs_manager.paths).is_favorite("demo")


def test_themes():
    tm = ThemeManager()
    assert tm.is_valid("midnight")
    assert not tm.is_valid("nope")
    assert all("--bg" in t.variables for t in tm.all())
    # Every theme variable must be a valid hex colour (guards typos).
    import re
    for t in tm.all():
        for value in t.variables.values():
            assert re.fullmatch(r"#[0-9A-Fa-f]{6}", value), (t.id, value)
