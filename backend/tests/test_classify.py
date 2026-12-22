from pokelytics.classify import classify, classify_with_usage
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


def test_the_attacker_is_enough_when_the_pair_name_is_the_only_dragapult():
    only_dragapult = classify(["Dragapult ex"], ARCHETYPES)
    assert only_dragapult is not None
    assert only_dragapult.slug == "dragapult-dudunsparce"
    pair = classify(["Dragapult ex", "Dudunsparce"], ARCHETYPES)
    assert pair is not None
    assert pair.slug == "dragapult-dudunsparce"


def test_dudunsparce_does_not_decide_the_deck():
    archetypes = [
        Archetype("dragapult-ex", "Dragapult", 9.0, 52.0, 1697),
        Archetype("dragapult-dudunsparce", "Dragapult Dudunsparce", 2.0, 56.0, 382),
        Archetype("lopunny-dudunsparce", "Lopunny Dudunsparce", 2.0, 54.0, 371),
        Archetype("mega-lopunny-ex", "Mega Lopunny", 0.1, 39.0, 24),
    ]
    dragapult = classify(["Dragapult ex", "Dunsparce", "Dudunsparce", "Drakloak"], archetypes)
    assert dragapult is not None
    assert dragapult.slug == "dragapult-ex"
    lopunny = classify(["Mega Lopunny ex", "Dudunsparce", "Buneary"], archetypes)
    assert lopunny is not None
    assert lopunny.slug == "mega-lopunny-ex"
    engine_only = classify(["Dunsparce", "Dudunsparce"], archetypes)
    assert engine_only is None


def test_unknown_when_nothing_matches():
    assert classify(["Snom"], ARCHETYPES) is None


def test_a_trainer_breaks_the_tie_when_the_pokemon_is_ambiguous():
    archetypes = [
        Archetype("dragapult", "Dragapult", 9.0, 50.0, 1000),
        Archetype("dragapult-box", "Dragapult Box", 3.0, 52.0, 300),
    ]
    usage = {
        "dragapult": {"dragapult": 3.2, "ultra ball": 4.0, "night stretcher": 1.2},
        "dragapult-box": {"dragapult": 3.2, "ultra ball": 4.0},
    }
    chosen = classify_with_usage(
        ["Dragapult ex"],
        ["Dragapult ex", "Night Stretcher", "Ultra Ball"],
        archetypes,
        usage,
    )
    assert chosen is not None
    assert chosen.slug == "dragapult"


def test_staple_trainers_do_not_choose_the_deck():
    archetypes = [
        Archetype("lucario-hariyama", "Lucario Hariyama", 1.0, 50.0, 254),
        Archetype("dragapult-ex", "Dragapult", 9.0, 52.0, 1697),
        Archetype("rocket-mewtwo-ex", "Rocket's Mewtwo", 1.0, 48.0, 80),
        Archetype("rockets-honchkrow", "Rocket's Honchkrow", 1.0, 47.0, 40),
    ]
    usage = {
        "lucario-hariyama": {
            "mega lucario": 3.0,
            "ultra ball": 4.0,
            "poke pad": 4.0,
            "unfair stamp": 1.0,
            "boss's orders": 3.0,
        },
        "dragapult-ex": {
            "dragapult": 3.0,
            "ultra ball": 4.0,
            "poke pad": 4.0,
            "unfair stamp": 1.0,
            "boss's orders": 3.0,
        },
        "rocket-mewtwo-ex": {
            "rocket's mewtwo": 3.0,
            "ultra ball": 4.0,
            "boss's orders": 2.0,
            "team rocket's petrel": 3.0,
        },
        "rockets-honchkrow": {
            "rocket's honchkrow": 3.0,
            "ultra ball": 4.0,
            "boss's orders": 2.0,
            "team rocket's proton": 2.0,
        },
    }
    staples = classify_with_usage(
        [],
        ["Ultra Ball", "Poké Pad", "Unfair Stamp", "Boss's Orders"],
        archetypes,
        usage,
    )
    assert staples is None
    rocket = classify_with_usage(
        [],
        ["Ultra Ball", "Team Rocket's Petrel"],
        archetypes,
        usage,
    )
    assert rocket is not None
    assert rocket.slug == "rocket-mewtwo-ex"
    gengar = classify_with_usage(
        ["Gastly", "Mega Gengar ex"],
        ["Gastly", "Mega Gengar ex", "Ultra Ball", "Poké Pad", "Unfair Stamp"],
        archetypes + [Archetype("mega-gengar-ex", "Mega Gengar", 1.0, 50.0, 90)],
        usage | {"mega-gengar-ex": {"mega gengar": 3.0, "ultra ball": 4.0}},
    )
    assert gengar is not None
    assert gengar.slug == "mega-gengar-ex"


def test_a_clear_pokemon_match_is_left_alone():
    chosen = classify_with_usage(
        ["N's Zorua", "N's Zoroark ex", "N's Zoroark ex"],
        ["N's Zorua", "N's Zoroark ex", "Night Stretcher"],
        ARCHETYPES,
        {
            "ns-zoroark": {"n's zoroark": 1.0},
            "fezandipiti": {"fezandipiti": 4.0, "night stretcher": 4.0},
        },
    )
    assert chosen is not None
    assert chosen.slug == "ns-zoroark"
