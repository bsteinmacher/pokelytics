from pokelytics.limitless import parse_archetypes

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
