from datetime import datetime, timezone

from pokelytics.sets import load_sets, set_for_match


def test_set_for_match_uses_the_latest_released_set(tmp_path):
    (tmp_path / "item-set-database-me5_0.0.json").write_text(
        '{"date": {"from": "2026-08-01T17:00:00Z"}}',
        encoding="utf-8",
    )
    (tmp_path / "item-set-database-me6_0.0.json").write_text(
        '{"date": {"from": "2026-11-05T17:00:00Z"}}',
        encoding="utf-8",
    )
    (tmp_path / "booster-me5_0.0.json").write_text("{}", encoding="utf-8")
    (tmp_path / "booster-me6_0.0.json").write_text(
        '{\\"displayName\\": \\"Delta Reign Booster Pack\\"}',
        encoding="utf-8",
    )
    sets = load_sets(tmp_path)
    assert [item.code for item in sets] == ["me5", "me6"]
    assert sets[1].name == "Delta Reign"
    assert sets[1].limitless_code == "DLR"
    played = datetime(2026, 11, 27, tzinfo=timezone.utc)
    assert set_for_match(sets, played).code == "me6"
    before = datetime(2026, 9, 1, tzinfo=timezone.utc)
    assert set_for_match(sets, before).code == "me5"


def test_a_listed_build_and_battle_set_joins_the_mega_evolution_block(tmp_path):
    cache = tmp_path / "config-cache"
    cache.mkdir()
    (cache / "item-set-database-sv2_0.0.json").write_text(
        '{"date": {"from": "2023-06-08T17:00:00Z"}}',
        encoding="utf-8",
    )
    (cache / "item-set-database-me6_0.0.json").write_text(
        '{"date": {"from": "2026-11-05T17:00:00Z"}}',
        encoding="utf-8",
    )
    (cache / "booster-me6_0.0.json").write_text("{}", encoding="utf-8")
    folder = tmp_path / "localization-cache" / "20200101_0000"
    folder.mkdir(parents=True)
    (folder / "en").write_text(
        '{"tcg_sv2": "<i>Scarlet & Violet—Paldea Evolved</i>"}',
        encoding="utf-8",
    )
    sets = load_sets(cache)
    assert [(item.code, item.name, item.limitless_code) for item in sets] == [
        ("sv2", "Paldea Evolved", "PAL"),
        ("me6", "ME6", "DLR"),
    ]


def test_load_sets_keeps_mega_evolution_boosters_only(tmp_path):
    samples = {
        "sv10": "2025-05-15T17:00:00Z",
        "mee": "2025-09-25T17:00:00Z",
        "deck-customization": "2026-09-15T17:00:00Z",
        "me5-5c": "2026-09-15T17:00:00Z",
        "me6": "2026-11-05T17:00:00Z",
    }
    for code, released in samples.items():
        (tmp_path / f"item-set-database-{code}_0.0.json").write_text(
            f'{{"date": {{"from": "{released}"}}}}',
            encoding="utf-8",
        )
    (tmp_path / "booster-me6_0.0.json").write_text("{}", encoding="utf-8")
    (tmp_path / "booster-sv10_0.0.json").write_text("{}", encoding="utf-8")
    sets = load_sets(tmp_path)
    assert [item.code for item in sets] == ["me6"]
