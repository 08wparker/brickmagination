# Examples

Real runs, copied from this project's own `runs/` folders (December 2026). Each folder holds the final render
(`final_home.png`), the instructions PDF (`instructions.pdf`), the final `build.py` and `model.mpd`, the model's `brief.json`, and a
trimmed `result.json` (machine-specific paths removed). Every result is a **single run**: another run of the same prompt can differ a
lot in cost, time and quality. Costs are estimates at list price from token counts; see [../docs/costs.md](../docs/costs.md).
Open `model.mpd` in any LDraw viewer, or print `instructions.pdf`.

| picture | example | prompt | model | pieces | est. cost | build time | booklet |
|---|---|---|---|---|---|---|---|
| <img src="duck/final_home.png" width="110"> | [Duck](duck/) | a small yellow duck | gemini-4-hydrogen | 42 | $0.43 | 3.5 min | 13 pages; 4.0 min |
| <img src="red-mushroom/final_home.png" width="110"> | [Red mushroom](red-mushroom/) | a small red mushroom | gemini-4-hydrogen | 28 | $0.14 | 1.6 min | 10 pages; 1.6 min |
| <img src="castle-60/final_home.png" width="110"> | [Castle, 60](castle-60/) | a small castle: four walls, corner towers and a gate | gemini-4-neon | 57 | $0.58 | 4.3 min | 13 pages; 3.6 min |
| <img src="pirate-ship-60/final_home.png" width="110"> | [Pirate ship, 60](pirate-ship-60/) | a small pirate ship with no sails: hull, deck and a raised stern | gemini-4-neon | 60 | $1.14 | 6.2 min | 13 pages; 4.5 min |
| <img src="castle-150/final_home.png" width="110"> | [Castle, 150](castle-150/) | a castle, about 150 pieces: four walls with battlements, four corner towers, a gatehouse with an arched ... | gemini-4-neon | 170 | $1.60 | 9.2 min | 28 pages; 30.6 min |
| <img src="pirate-ship-150/final_home.png" width="110"> | [Pirate ship, 150](pirate-ship-150/) | a pirate ship with no sails, about 150 pieces: shaped bow, deck with railing, stern cabin with windows, ... | gemini-4-neon | 166 | $1.65 | 11.8 min | 31 pages; 32.8 min |
| <img src="pirate-ship-150-by-sections/final_home.png" width="110"> | [Pirate ship, 150, built by sections](pirate-ship-150-by-sections/) | a pirate ship with no sails, about 150 pieces: shaped bow, deck with railing, stern cabin with windows, ... | gemini-4-hydrogen | 155 | $2.83 | 20.0 min | 28 pages; 18.6 min |
| <img src="castle-400/final_home.png" width="110"> | [Castle, 400](castle-400/) | a castle, about 400 pieces: outer walls with battlements, four corner towers of different heights, a ... | gemini-4-neon | 449 | $3.98 | 14.9 min | 77 pages; 17.8 min |
| <img src="pirate-ship-400/final_home.png" width="110"> | [Pirate ship, 400](pirate-ship-400/) | a pirate ship with no sails, about 400 pieces: tapered keel and shaped bow, main deck with railing, ... | gemini-4-neon | 449 | $6.61 | 18.7 min | 72 pages; 30.1 min |
| <img src="galleon-1000/final_home.png" width="110"> | [Galleon, 1,000](galleon-1000/) | a pirate galleon with no sails, about 1,000 pieces: full hull with tapered keel and shaped bow, ... | gemini-4-neon | 1053 | $11.28 | 16.9 min | 161 pages (first 12 included); 10.9 min |

Notes:

- "Booklet" is the pages of the PDF and the time it took to make at the time of the run. Booklet times for the 150 and 400-piece
  builds were recorded before LPub3D renders were batched; see [../docs/costs.md](../docs/costs.md).
- **Galleon (1,000):** its `build.py` was written before the script guard existed and is kept as is for reference. Today the
  guard rejects it (it uses `getattr` and `inspect`), so `brickmagination instructions` will not rerun it; `kit.stack` is the supported
  way to place parts on top of each other now. Only the first 12 of its 161 PDF pages are included to keep this repository small.
- "By sections" means `brickmagination run-modules` (experimental): modules are built separately and joined.
- The red mushroom was run with an explicit provider prefix (`gemini:gemini-4-hydrogen`).

![Same prompts at 60, 150 and 400 pieces, on two models](size-ladder.png)

The ladder above shows the same prompts at three sizes on both Gemini models, with piece count, cost and build time under each picture.

The same prompt on seven models (a red fire engine, about 100 pieces, one run each, an illustration and not a ranking) is in
[fire-engine-providers](fire-engine-providers/).

More: [manuals](manuals/README.md) (every instruction booklet we can publish, with an index) and [comparisons](comparisons/README.md)
(sheets that put several builds side by side).
