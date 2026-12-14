# Comparison sheets

Pictures that put several builds side by side. Every number on them comes from the `result.json` of that run.
Each build is a **single run**, so these show what happened once, not what to expect. Costs are list-price estimates from token counts.

| sheet | what it shows |
|---|---|
| [fire-engine-providers.png](fire-engine-providers.png) | The same prompt (a red fire engine, about 100 pieces) on eight models, with pieces, cost and time. One model has no list price, so it shows "price n/a". |
| [size-ladder-labeled.png](size-ladder-labeled.png) | A pirate ship and a castle at 60, 150 and 400 pieces on gemini-4-hydrogen and gemini-4-neon, plus the 150-piece builds made by sections. "not run" marks combinations we did not try. |
| [whole-vs-sections-150.png](whole-vs-sections-150.png) | The 150-piece ship and castle built whole, next to the same builds made by sections (`run-modules`), all on gemini-4-hydrogen. |
| [refine-before-after-60.png](refine-before-after-60.png) | The 60-piece ship and castle before and after the review rounds (`refine`), on both Gemini models. The change is small. |
| [all-small-builds.png](all-small-builds.png) | Every small run we made (28 to 60 pieces): mushroom, house, tree, duck, ship, castle and a bench, on several models including gemini-4-carbon. The captions are the run names. |

The booklets for these builds are in [../manuals](../manuals/README.md). Larger pictures of the fire engines are in
[../fire-engine-providers](../fire-engine-providers/README.md).
