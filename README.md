# Pokelytics

Local match history for Pokémon TCG Live. It reads the battle logs saved by `ptcgl-logkeeper` and shows win rate, decks, and matchups in the browser.

The game log does not name your deck or the mode. Pokelytics guesses the deck from the Pokémon that reached the board, using archetype names from [Limitless](https://play.limitlesstcg.com/decks?game=PTCG). You can correct the deck and the mode on a match. A match is ranked until you mark it as prerelease or casual.

## Run

```bash
python -m venv .venv
.venv/bin/pip install -e .
cd web && npm install && npm run build && cd ..
.venv/bin/pokelytics serve
```

Open http://127.0.0.1:8787 . The server stays on this computer.

`config.toml` sets your screen name, the log folder, and the game's config cache (used for set names and release dates).

## Tests

```bash
.venv/bin/pytest
```
