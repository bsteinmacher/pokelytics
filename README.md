# Pokelytics

Histórico local de partidas do Pokémon TCG Live. O app lê o log da batalha e mostra vitórias, decks e confrontos no navegador.

Este projeto foi construído com agentes de IA. A regra do produto, a revisão e o teste ficaram comigo.

![Tela inicial do Pokelytics](docs/screenshots/home.png)

![Histórico de partidas](docs/screenshots/history.png)

Local match history for Pokémon TCG Live. It reads the battle logs saved by `ptcgl-logkeeper` and shows them in the browser, with win rate, decks, and matchups.

The game log does not name your deck or the mode. Pokelytics guesses the deck from the Pokémon that reached the board, using archetype names from [Limitless](https://play.limitlesstcg.com/decks?game=PTCG). You can correct the deck and the mode on a match. Build & Battle is detected from the cards and the promo. Casual stays manual.

Build & Battle rotates a set every two weeks and always uses four decks. Register those four names once per set, then pick the set and the deck on the match. The set is preselected from the cards in the log when that is possible.

The set list is the Mega Evolution block, plus any older set that has a Build & Battle list. A Mega Evolution set is included when the game cache has a booster file for it. Basic energy and cosmetic lists stay out.

## Run

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
cd web && npm install && cd ..
.venv/bin/pokelytics serve
```

Open http://127.0.0.1:3100 . The API stays on http://127.0.0.1:8787 and is not opened directly. `pokelytics serve` builds the web app the first time and again when the web files change, then starts both. If either one stops, both stop.

For development, run the two processes yourself:

```bash
.venv/bin/uvicorn pokelytics.api:create_app --factory --reload --host 127.0.0.1 --port 8787
cd web && npm run dev
```

`config.toml` sets your screen name, the log folder, and the game's config cache (used for set names and release dates).

## Tests

```bash
.venv/bin/pytest
```

## Screen tools

`tools/` holds the programs that export a match and start the game. They use the system Python, not the virtualenv above. The reader needs OpenCV, NumPy, and evdev, plus `grim`, Hyprland, `notify-send`, and `wl-paste`. The clipboard bridge needs `libX11`.

- `ptcgl-autoclick` watches the game window, clicks through the battle log, and records the rank and the mode of the screen after Continue. Button and tab images live in `tools/templates/`.
- `ptcgl-logkeeper` saves the exported battle log and the client-log slice since the previous export.
- `ptcgl-clipboard-bridge` reads the X11 clipboard, where the game's copy lands, and hands a new battle log to the keeper.
- `ptcgl-launch` starts the reader, runs the game, and stops the reader when the game exits.

Link the four programs into `~/.local/bin`. The Steam launch option stays `~/.local/bin/ptcgl-launch %command% --no-sandbox`.
