from pokelytics.classify import classify
from pokelytics.limitless import Archetype

ARCHETYPES = [
    Archetype("iron-thorns-ex", "Iron Thorns", 0.8, 43.0, 100),
    Archetype("ns-zoroark", "N's Zoroark", 4.0, 50.0, 500),
    Archetype("fezandipiti", "Fezandipiti", 0.1, 40.0, 10),
    Archetype("mega-golisopod-ex", "Mega Golisopod", 1.0, 44.0, 170),
    Archetype("dragapult-dudunsparce", "Dragapult Dudunsparce", 2.0, 56.0, 280),
]


def test_repeated_attacker_beats_a_single_staple():
    names = ["Fezandipiti ex", "N's Zorua", "N's Zoroark ex", "N's Zoroark ex"]
    chosen = classify(names, ARCHETYPES)
    assert chosen is not None
    assert chosen.slug == "ns-zoroark"


def test_both_names_required_for_a_pair():
    only_dragapult = classify(["Dragapult ex"], ARCHETYPES)
    assert only_dragapult is None
    pair = classify(["Dragapult ex", "Dudunsparce"], ARCHETYPES)
    assert pair is not None
    assert pair.slug == "dragapult-dudunsparce"


def test_unknown_when_nothing_matches():
    assert classify(["Snom"], ARCHETYPES) is None
