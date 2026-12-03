from pokelytics.limitless import match_deck_id, parse_archetypes, parse_deck_index, parse_usage_cards

HTML = """
<table>
<tr>
  <td>27</td>
  <td><a href="/decks/iron-thorns-ex?format=standard&amp;set=DLR">Iron Thorns</a></td>
  <td>119</td>
  <td>0.87%</td>
  <td>210 - 268 - 1</td>
  <td>43.84%</td>
</tr>
<tr>
  <td></td>
  <td><a href="/decks/iron-thorns-ex/matchups?set=DLR">Matchups</a></td>
</tr>
</table>
"""


def test_parse_deck_row_and_skip_matchup_link():
    found = parse_archetypes(HTML)
    assert len(found) == 1
    deck = found[0]
    assert deck.slug == "iron-thorns-ex"
    assert deck.name == "Iron Thorns"
    assert deck.share == 0.87
    assert deck.win_rate == 43.84
    assert deck.count == 119


INDEX = """
<td><a href="/decks/284">Dragapult <span class="annotation">ex</span></a></td>
<td><a href="/decks/10">Dragapult Dudunsparce</a></td>
"""

CARDS = """
<div class="decklist-card" data-name="Dragapult ex">
  <span class="card-count">3.20</span><span class="card-name">Dragapult ex</span>
</div>
<div class="decklist-card" data-name="Lillie&#039;s Determination">
  <span class="card-count">3.50</span><span class="card-name">Lillie&#039;s Determination</span>
</div>
<div class="decklist-card" data-name="Night Stretcher">
  <span class="card-count">1.10</span><span class="card-name">Night Stretcher</span>
</div>
"""


def test_usage_page_gives_average_copies_and_matches_the_archetype_name():
    index = parse_deck_index(INDEX)
    assert match_deck_id("Dragapult", index) == "284"
    assert match_deck_id("Dragapult Dudunsparce", index) == "10"
    wider = [
        ("1", "Slowking Seek Inspiration"),
        ("2", "Alakazam Dudunsparce"),
        ("3", "Alakazam Powerful Hand"),
        ("4", "Dhelmise Hide n' Sneak"),
    ]
    assert match_deck_id("Slowking", wider) == "1"
    assert match_deck_id("Dhelmise", wider) == "4"
    assert match_deck_id("Alakazam", wider) is None
    assert match_deck_id("Alakazam Dudunsparce", wider) == "2"
    cards = parse_usage_cards(CARDS)
    assert [(card.name, card.copies) for card in cards] == [
        ("Dragapult ex", 3.2),
        ("Lillie's Determination", 3.5),
        ("Night Stretcher", 1.1),
    ]


SPRITES = """
<tr>
  <td>17</td>
  <td><img class="pokemon" src="https://r2.limitlesstcg.net/pokemon/gen9/dipplin.png"/><img class="pokemon" src="https://r2.limitlesstcg.net/pokemon/gen9/thwackey.png"/></td>
  <td><a href="/decks/festival-lead?format=standard">Festival Lead</a></td>
  <td>368</td>
  <td>2.00%</td>
  <td>50.19%</td>
</tr>
"""


def test_a_deck_keeps_both_limitless_sprites():
    found = parse_archetypes(SPRITES)
    deck = found[0]
    assert deck.icons == ("dipplin", "thwackey")
    assert deck.icon == "dipplin"
