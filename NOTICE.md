# Third-party notices

brickmagination is MIT licensed (see `LICENSE`). It depends on the software and data below, which keep their own licences.
"Checked" means the licence text or metadata was read in the installed package or application on the author's machine
on 2026-12-12. "Not checked" means it was not, and the link is where to look.

## Python packages (installed from PyPI, not copied into this repository)

| Package | Licence | Checked |
|---|---|---|
| `brickagent` 0.1.0 (Peter Kulits) | MIT | Yes: `License-Expression: MIT` and the bundled LICENSE file |
| `bricknet` 0.1.1 (Peter Kulits) | MIT | Yes: same. This covers the code and the catalog data in the package |
| `pybullet` 3.2.7 (Erwin Coumans and others) | zlib | Yes: `License: zlib` and bundled LICENSE.txt, which says files under `Extras` and `examples/ThirdPartyLibs` have other licences |
| `Pillow` 13.0.0 | MIT-CMU (HPND style) | Yes: `License-Expression: MIT-CMU` |
| `pypdf` 7.3.1 | BSD-3-Clause | Yes |
| `numpy`, `scipy`, `platformdirs` (pulled in by brickagent / bricknet) | BSD-style / MIT | numpy checked (BSD-3-Clause and others); the other two not checked |
| `pypdfium2`, `pytest` (development only) | Apache-2.0 / BSD-3 and MIT | Not checked |

The prompt text in `src/brickmagination/prompts.py` is informed by the upstream BrickAgent agent prompt (MIT).

## BrickNet collision meshes (downloaded by you, not in this repository)

`python -m bricknet fetch-meshes` downloads about 1 GB of convex collision meshes from the BrickNet authors' file host. They
are derived from the LDraw parts library. The bricknet package metadata does not state a licence for this download, so its
terms are **not checked**. See https://kulits.github.io/BrickNet/ and the BrickNet repository.

## LPub3D (separate program, not bundled)

brickmagination runs the LPub3D command line (`LPub3D --process-export ...`) as a separate program to render images and export
the instructions PDF. It is not included, linked or modified. LPub3D is licensed GPL-3 (checked: the `COPYING.txt` inside
the installed app lists GPL-3 for the main application, with other licences for some parts) and is by Trevor Sandy,
https://github.com/trevorsandy/lpub3d. You install it yourself. Calling a GPL program through its command line does not
make brickmagination a derivative of it; this is the author's understanding, not legal advice.

## LDraw parts library

Rendered images and PDFs show parts from the LDraw parts library, which LPub3D ships and brickmagination reads through it. LDraw.org
licenses the library under CC BY 2.0 and CC BY 4.0 (checked: `CAreadme.txt` in the library copy bundled with LPub3D; the
part headers of older parts such as 3001 say "CCAL version 2.0", which that readme calls the deprecated wording for the same
licence). Both require attribution to the LDraw authors: https://www.ldraw.org/. brickmagination does not redistribute the library.
If you publish models or PDFs made with it, credit LDraw and the part authors as the licence asks.

## Google Gemini API

Models are called through the Gemini API with your own key. Your use is subject to Google's terms, including the Gemini API
Additional Terms of Service and the Generative AI Prohibited Use Policy: https://ai.google.dev/gemini-api/terms. **Not
checked** in this session (no network use). Read them for yourself, in particular what they say about data you send (prompts and
reference images are sent to Google) and about output, and note that free-tier and paid-tier terms about data use differ.

## Trademarks

LEGO® is a trademark of the LEGO Group, which does not sponsor, authorize or endorse this project. Other names are the
property of their owners.

## Rebrickable (optional, for `brickmagination inventory --sets`)

`brickmagination inventory --sets ...` reads part lists from the Rebrickable web API (https://rebrickable.com/api/) with your own free
key. Only the key and set numbers are sent. Answers are cached on your machine in `inventory/cache/` and that folder is git-ignored;
brickmagination does not redistribute Rebrickable data. Rebrickable's terms apply to your use of its API, which is **not checked** here.
The set-parts answers carry Rebrickable's LDraw part and colour ids, which is how parts and colours are mapped; where a colour has no
LDraw id the name is matched against the engine's colour names. The earlier prototype's Rebrickable-to-LDraw colour file was empty, so
no data was copied from it. Its code was only used as a pointer to the API endpoint; the Python here is new.
