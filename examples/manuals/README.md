# Instruction manuals

Full instruction booklets (PDF) for every build in this project that we can publish. Open one to see what a model's brick
design looks like as step-by-step instructions with a parts list.

Every number comes from that run's `result.json`. Every result is a **single run**, so another run of the same prompt can differ a lot.
Costs are list-price estimates from token counts (Gemini input without the 1.25x uplift, see [../../docs/costs.md](../../docs/costs.md)).
"Not recorded" means no run folder holds the value. "Build time" is the model run only, not the booklet.
Files named `<subject>-<pieces>-<model>.pdf` are in this folder. Rows that link to `../<example>/instructions.pdf` are the same
booklets that sit beside their `build.py` and `model.mpd` in the example folder, so they are not stored twice.

The eight fire-engine booklets are the same prompt on eight models; see [../fire-engine-providers](../fire-engine-providers/README.md).
The pictures on all the sheets are in [../comparisons](../comparisons/README.md).

| picture | subject | prompt | model | pieces | pages | est. cost | build time | file | size |
|---|---|---|---|---|---|---|---|---|---|
| <img src="../duck/final_home.png" width="80"> | Duck | a small yellow duck | gemini-4-hydrogen | 42 | 13 | $0.43 | 3.5 min | [duck/instructions.pdf](../duck/instructions.pdf) | 1.3 MB |
| <img src="../red-mushroom/final_home.png" width="80"> | Red mushroom | a small red mushroom | gemini-4-hydrogen | 28 | 10 | $0.14 | 1.6 min | [red-mushroom/instructions.pdf](../red-mushroom/instructions.pdf) | 1.1 MB |
| <img src="../castle-60/final_home.png" width="80"> | Castle, 60 | a small castle: four walls, corner towers and a gate | gemini-4-neon | 57 | 13 | $0.58 | 4.3 min | [castle-60/instructions.pdf](../castle-60/instructions.pdf) | 1.2 MB |
| <img src="../pirate-ship-60/final_home.png" width="80"> | Pirate ship, 60 | a small pirate ship with no sails: hull, deck and a raised stern | gemini-4-neon | 60 | 13 | $1.14 | 6.2 min | [pirate-ship-60/instructions.pdf](../pirate-ship-60/instructions.pdf) | 1.4 MB |
| <img src="../castle-150/final_home.png" width="80"> | Castle, 150 | a castle, about 150 pieces: four walls with battlements, four corner towers, a gatehous... | gemini-4-neon | 170 | 28 | $1.60 | 9.2 min | [castle-150/instructions.pdf](../castle-150/instructions.pdf) | 2.8 MB |
| <img src="../pirate-ship-150/final_home.png" width="80"> | Pirate ship, 150 | a pirate ship with no sails, about 150 pieces: shaped bow, deck with railing, stern cab... | gemini-4-neon | 166 | 31 | $1.65 | 11.8 min | [pirate-ship-150/instructions.pdf](../pirate-ship-150/instructions.pdf) | 3.5 MB |
| <img src="../pirate-ship-150-by-sections/final_home.png" width="80"> | Pirate ship, 150, by sections | a pirate ship with no sails, about 150 pieces: shaped bow, deck with railing, stern cab... | gemini-4-hydrogen | 155 | 28 | $2.83 | 20.0 min | [pirate-ship-150-by-sections/instructions.pdf](../pirate-ship-150-by-sections/instructions.pdf) | 3.3 MB |
| <img src="../castle-400/final_home.png" width="80"> | Castle, 400 | a castle, about 400 pieces: outer walls with battlements, four corner towers of differe... | gemini-4-neon | 449 | 77 | $3.98 | 14.9 min | [castle-400/instructions.pdf](../castle-400/instructions.pdf) | 7.6 MB |
| <img src="../pirate-ship-400/final_home.png" width="80"> | Pirate ship, 400 | a pirate ship with no sails, about 400 pieces: tapered keel and shaped bow, main deck w... | gemini-4-neon | 449 | 72 | $6.61 | 18.7 min | [pirate-ship-400/instructions.pdf](../pirate-ship-400/instructions.pdf) | 9.1 MB |
| <img src="../galleon-1000/final_home.png" width="80"> | Galleon, 1,000 (excerpt, first 12 of 161 pages) | a pirate galleon with no sails, about 1,000 pieces: full hull with tapered keel and sha... | gemini-4-neon | 1053 | 161 | $11.28 | 16.9 min | [galleon-1000/instructions.pdf](../galleon-1000/instructions.pdf) | 1.1 MB |
| <img src="thumbs/pirate-ship-59-gemini-4-hydrogen.png" width="80"> | Pirate ship, 60 | a small pirate ship with no sails: hull, deck and a raised stern | gemini-4-hydrogen | 59 | 13 | $0.72 | 4.4 min | [pirate-ship-59-gemini-4-hydrogen.pdf](pirate-ship-59-gemini-4-hydrogen.pdf) | 1.5 MB |
| <img src="thumbs/castle-53-gemini-4-hydrogen.png" width="80"> | Castle, 60 | a small castle: four walls, corner towers and a gate | gemini-4-hydrogen | 53 | 11 | $0.26 | 2.5 min | [castle-53-gemini-4-hydrogen.pdf](castle-53-gemini-4-hydrogen.pdf) | 1.0 MB |
| <img src="thumbs/castle-167-gemini-4-hydrogen.png" width="80"> | Castle, 150 | a castle, about 150 pieces: four walls with battlements, four corner towers, a gatehous... | gemini-4-hydrogen | 167 | 26 | $0.75 | 5.4 min | [castle-167-gemini-4-hydrogen.pdf](castle-167-gemini-4-hydrogen.pdf) | 2.6 MB |
| <img src="thumbs/pirate-ship-170-gemini-4-hydrogen.png" width="80"> | Pirate ship, 150 | a pirate ship with no sails, about 150 pieces: shaped bow, deck with railing, stern cab... | gemini-4-hydrogen | 170 | 29 | $1.58 | 8.6 min | [pirate-ship-170-gemini-4-hydrogen.pdf](pirate-ship-170-gemini-4-hydrogen.pdf) | 3.5 MB |
| <img src="thumbs/castle-163-by-sections-gemini-4-hydrogen.png" width="80"> | Castle, 150, by sections | a castle, about 150 pieces: four walls with battlements, four corner towers, a gatehous... | gemini-4-hydrogen | 163 | 27 | $1.45 | 13.1 min | [castle-163-by-sections-gemini-4-hydrogen.pdf](castle-163-by-sections-gemini-4-hydrogen.pdf) | 2.5 MB |
| <img src="thumbs/red-house-55-gemini-4-neon.png" width="80"> | Small red house | a small red house with a sloped roof and a door | gemini-4-neon | 55 | None | $0.63 | 4.4 min | [red-house-55-gemini-4-neon.pdf](red-house-55-gemini-4-neon.pdf) | 1.4 MB |
| <img src="thumbs/green-tree-48-gemini-4-carbon.png" width="80"> | Small green tree | a simple green tree with a brown trunk | gemini-4-carbon | 48 | None | $0.89 | 6.2 min | [green-tree-48-gemini-4-carbon.pdf](green-tree-48-gemini-4-carbon.pdf) | 1.6 MB |
| <img src="thumbs/fire-engine-83-claude-opus-5-5.png" width="80"> | Red fire engine, 100 | a red fire engine with a grey extending ladder, black wheels and a white stripe, about... | claude-opus-5-5 | 83 | 16 | $0.38 | 2.1 min | [fire-engine-83-claude-opus-5-5.pdf](fire-engine-83-claude-opus-5-5.pdf) | 1.7 MB |
| <img src="thumbs/fire-engine-90-kimi-k3.png" width="80"> | Red fire engine, 100 | a red fire engine with a grey extending ladder, black wheels and a white stripe, about... | kimi-k3 | 90 | 16 | $1.08 | 15.6 min | [fire-engine-90-kimi-k3.pdf](fire-engine-90-kimi-k3.pdf) | 1.8 MB |
| <img src="thumbs/fire-engine-104-kimi-k3p1-pro.png" width="80"> | Red fire engine, 100 | a red fire engine with a grey extending ladder, black wheels and a white stripe, about... | kimi-k3p1-pro | 104 | 18 | not recorded | 12.4 min | [fire-engine-104-kimi-k3p1-pro.pdf](fire-engine-104-kimi-k3p1-pro.pdf) | 2.1 MB |
| <img src="thumbs/fire-engine-94-qwen3p8-max.png" width="80"> | Red fire engine, 100 | a red fire engine with a grey extending ladder, black wheels and a white stripe, about... | qwen3p8-max | 94 | 16 | $1.26 | 17.1 min | [fire-engine-94-qwen3p8-max.pdf](fire-engine-94-qwen3p8-max.pdf) | 1.8 MB |
| <img src="thumbs/fire-engine-108-gemini-4-neon.png" width="80"> | Red fire engine, 100 | a red fire engine with a grey extending ladder, black wheels and a white stripe, about... | gemini-4-neon | 108 | 23 | $0.74 | 6.8 min | [fire-engine-108-gemini-4-neon.pdf](fire-engine-108-gemini-4-neon.pdf) | 2.5 MB |
| <img src="thumbs/fire-engine-100-gpt-6.1-sol.png" width="80"> | Red fire engine, 100 | a red fire engine with a grey extending ladder, black wheels and a white stripe, about... | gpt-6.1-sol | 100 | 19 | $0.29 | 3.6 min | [fire-engine-100-gpt-6.1-sol.pdf](fire-engine-100-gpt-6.1-sol.pdf) | 2.1 MB |
| <img src="thumbs/fire-engine-100-gpt-6.2-astra.png" width="80"> | Red fire engine, 100 | a red fire engine with a grey extending ladder, black wheels and a white stripe, about... | gpt-6.2-astra | 100 | 24 | $0.62 | 2.1 min | [fire-engine-100-gpt-6.2-astra.pdf](fire-engine-100-gpt-6.2-astra.pdf) | 2.6 MB |
| <img src="thumbs/fire-engine-99-gpt-6.3-astra.png" width="80"> | Red fire engine, 100 | a red fire engine with a grey extending ladder, black wheels and a white stripe, about... | gpt-6.3-astra | 99 | 22 | $0.55 | 2.0 min | [fire-engine-99-gpt-6.3-astra.pdf](fire-engine-99-gpt-6.3-astra.pdf) | 2.4 MB |
| <img src="thumbs/cottage-39-hand-made.png" width="80"> | Cottage (hand-made sample) (pieces counted from the .mpd; no model run) | hand-made sample model (no model run) | hand-made sample | 39 | 11 | not recorded | not recorded | [cottage-39-hand-made.pdf](cottage-39-hand-made.pdf) | 1.2 MB |
| <img src="thumbs/bridge-7-hand-made.png" width="80"> | Bridge (hand-made sample) (pieces counted from the .mpd; no model run) | hand-made sample model (no model run) | hand-made sample | 7 | 6 | not recorded | not recorded | [bridge-7-hand-made.pdf](bridge-7-hand-made.pdf) | 0.5 MB |
| | Galleon, 1,000 (full booklet) | a pirate galleon with no sails, about 1,000 pieces | gemini-4-neon | 1053 | 161 | $11.28 | 16.9 min | attached to the GitHub release | 20.0 MB |

Notes:

- **Galleon.** The full 161-page booklet is 20 MB. It is left out of this repository to keep it small and is attached to the GitHub
  release instead. The 12-page excerpt in `../galleon-1000/` is included.
- **Cottage and bridge** are hand-made sample models (`src/brickmagination/samples.py`), not model runs. Their piece counts come from the `.mpd` files.
- Left out on purpose: the booklets of a stand-alone reference-image test (a green bench), and the copies made by the review-round
  runs, which are byte-for-byte the same booklets as the 60-piece rows above.
