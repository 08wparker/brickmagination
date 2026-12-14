"""Run one prompt on one model per provider and write a labelled comparison.

    uv run python scripts/compare_providers.py "<prompt>" [--parts 100] [--models a,b,c] [--max-cost 4] [--dry-run]

A model whose provider key is not set is skipped with a line naming the variable (key values are never printed). Each
model runs alone through run_build then the instructions step, so a failure never stops the others. --dry-run spends nothing.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from brickmagination.agent import run_build, slugify
from brickmagination.cli import add_instructions
from brickmagination.providers import PROVIDERS, load_endpoint, load_var, provider_for, safe_model

DEFAULT_PROMPT = "a cartoon plumber character with a red cap, moustache and blue overalls, about 100 pieces"
OPENAI_PLACEHOLDER = "openai:SET-A-MODEL-ID"  # not a real model: pass --models or set OPENAI_MODEL
DEFAULT_MODELS = ("gemini:gemini-4-neon", "anthropic:claude-opus-5-5", OPENAI_PLACEHOLDER,
                  "fireworks:kimi-k3")  # one per provider


def default_models() -> list[str]:
    m = os.environ.get("OPENAI_MODEL")
    return [f"openai:{m}" if x == OPENAI_PLACEHOLDER and m else x for x in DEFAULT_MODELS]


def skip_reason(model: str) -> str | None:
    """None if the model can run, else one line saying why not. Never includes a key value."""
    if model == OPENAI_PLACEHOLDER:
        return "no OpenAI model chosen: pass --models openai:<model id> or set OPENAI_MODEL"
    try:
        prov, _ = provider_for(model)
    except Exception as e:
        return f"cannot use this model name: {e}"
    info = PROVIDERS[prov]
    if prov == "openai-compatible":
        return None if load_endpoint(info.key_env, info.base_url_env)[1] else f"skipped: no base URL, add {info.base_url_env}=... to .env"
    return None if load_var(info.key_env) else f"skipped: no key, add {info.key_env}=... to .env"


def plan(models: list[str]) -> list[tuple[str, str | None]]:
    return [(m, skip_reason(m)) for m in models]


def review_scores(run_dir: str) -> dict:
    try:
        from brickmagination.review import review

        return review(Path(run_dir)).scores
    except Exception:
        return {}


def name(r: dict) -> str:
    """The row's label: the model, plus the tag when the same model was run more than once."""
    return r.get("label") or r["model"]


def run_one(model: str, prompt: str, folder: Path, parts: int, max_cost: float, reasoning: str = "medium",
            max_total_tokens: int = 1_000_000, tag: str = "", palette: str | None = None) -> dict:
    d = folder / (safe_model(model) + (f"-{tag}" if tag else ""))
    label = f"{model} ({tag})" if tag else model
    try:
        r = run_build(prompt, model, run_dir=d, max_parts=parts, max_cost=max_cost, reasoning=reasoning,
                      max_total_tokens=max_total_tokens, palette=palette)
        r = add_instructions(r, folder)
        sc = review_scores(r["run_dir"])
        r["review"] = {k: sc.get(k) for k in ("overall", "tidiness")}
        r["status"] = "ok"
    except BaseException as e:  # one provider failing must not stop the rest
        if isinstance(e, KeyboardInterrupt):
            raise
        r = {"status": "failed", "run_dir": str(d), "valid": False, "error": " ".join(str(e).split())[:300]}
        d.mkdir(parents=True, exist_ok=True)
        (d / "failed.json").write_text(json.dumps({**r, "model": model, "label": label}))
    r["model"], r["label"] = model, label
    if (d / "result.json").exists():
        (d / "result.json").write_text(json.dumps(r, indent=1, default=str))
    return r


def _cost(r: dict) -> str:
    c = r.get("est_cost_usd")
    if c is not None:
        return f"${c:.2f}"
    t = (r.get("input_tokens") or 0) + (r.get("output_tokens") or 0)
    return f"{t:,} tokens (no price)" if t else "-"


def load_rows(folder: Path) -> list[dict]:
    """Rows for finished runs already in a folder (one subfolder per model with a result.json)."""
    rows = []
    for sub in sorted(folder.iterdir()) if folder.exists() else []:
        f = sub / "result.json"
        if sub.is_dir() and (sub / "failed.json").exists() and not f.exists():
            rows.append(json.loads((sub / "failed.json").read_text()))
        elif sub.is_dir() and f.exists():
            r = json.loads(f.read_text())
            sc = review_scores(r["run_dir"]) if r.get("run_dir") else {}
            r.update(status="ok", review={k: sc.get(k) for k in ("overall", "tidiness")})
            rows.append(r)
    return rows


def write_results(folder: Path, prompt: str, rows: list[dict], extra_notes: list[str] | None = None) -> Path:
    lines = [f"# Provider comparison: {prompt}", "",
             "| model | reasoning | valid | parts | turns | cost | build s | review overall | tidiness | stop reason | error |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    f = lambda v: f"{v:.2f}" if isinstance(v, (int, float)) else "-"  # noqa: E731
    for r in rows:
        if r["status"] == "skipped":
            lines.append(f"| {name(r)} | - | - | - | - | - | - | - | - | {r['reason']} | |")
            continue
        rv = r.get("review") or {}
        lines.append(f"| {name(r)} | {r.get('reasoning') or 'none sent (provider default)'} | {'yes' if r.get('valid') else 'no'} | {r.get('parts', '-')} | {r.get('turns', '-')} | "
                     f"{_cost(r)} | {r.get('seconds', '-')} | {f(rv.get('overall'))} | {f(rv.get('tidiness'))} | "
                     f"{r.get('stop_reason', r['status'])} | {r.get('error', '').replace('|', '/')} |")
    notes = [f"- {name(r)}: prompt was \"{r['prompt']}\"" for r in rows if r.get("prompt") and r["prompt"] != prompt]
    notes += [f"- {n}" for n in (extra_notes or [])]
    if notes:
        lines += ["", "Notes:", *notes]
    out = folder / "results.md"
    try:
        sheet = contact_sheet(folder, rows)
        if sheet:
            lines += ["", "![renders](contact_sheet.png)"]
    except ImportError:
        lines.append("(Pillow not installed: no contact sheet)")
    out.write_text("\n".join(lines) + "\n")
    return out


def contact_sheet(folder: Path, rows: list[dict]) -> Path | None:
    from PIL import Image, ImageDraw

    W, H, CAP = 420, 420, 76
    tiles = []
    for r in rows:
        tile = Image.new("RGB", (W, H + CAP), "white")
        dr = ImageDraw.Draw(tile)
        png = Path(r.get("run_dir", "")) / "final_home.png"
        if r["status"] == "ok" and png.exists():
            im = Image.open(png).convert("RGB")
            im.thumbnail((W, H))
            tile.paste(im, ((W - im.width) // 2, (H - im.height) // 2))
            cap = [name(r), f"{r.get('parts', '?')} parts, {_cost(r)}" + ("" if r.get("valid") else " (not valid)")]
        else:
            dr.text((W // 2 - 60, H // 2), "skipped: no key" if r["status"] == "skipped" else "failed", fill=(120, 0, 0))
            cap = [name(r), r.get("reason", "") if r["status"] == "skipped" else r.get("error", "no render")[:60]]
        import textwrap

        lines = textwrap.wrap(cap[0], 64)[:3] + textwrap.wrap(cap[1], 64)[:1]
        for i, ln in enumerate(lines):
            dr.text((8, H + 6 + 14 * i), ln, fill=(0, 0, 0) if i < len(lines) - 1 else (60, 60, 60))
        tiles.append(tile)
    if not tiles:
        return None
    sheet = Image.new("RGB", (W * len(tiles), H + CAP), "white")
    for i, t in enumerate(tiles):
        sheet.paste(t, (W * i, 0))
    p = folder / "contact_sheet.png"
    sheet.save(p)
    return p


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("prompt", nargs="?", default=DEFAULT_PROMPT)
    ap.add_argument("--parts", type=int, default=100, help="part cap per build")
    ap.add_argument("--models", help="comma-separated, extra models only by naming them; default: one per provider (set OPENAI_MODEL or pass an openai model)")
    ap.add_argument("--palette", default=None, metavar="FILE|mine", help="use only the bricks in this palette.json (see `bmag inventory`)")
    ap.add_argument("--max-cost", type=float, default=4.0, help="USD cap per model run (token cap where unpriced)")
    ap.add_argument("--max-total-tokens", type=int, default=1_000_000, help="token cap for models with no known price")
    ap.add_argument("--stop-spend", type=float, default=8.0, help="stop starting new models once estimated total passes this")
    ap.add_argument("--reasoning", choices=("low", "medium", "high"), default="medium", help="thinking level, same for every model")
    ap.add_argument("--out", default="runs")
    ap.add_argument("--into", help="add these models to an existing comparison folder (keeps its finished runs)")
    ap.add_argument("--tag", default="", help="subfolder/label suffix, to run the same model again (e.g. generic-prompt)")
    ap.add_argument("--note", action="append", default=[], metavar="LABEL=TEXT", help="with --report-only: footnote for a row")
    ap.add_argument("--no-report", action="store_true", help="do not write results.md / contact sheet (parallel runs)")
    ap.add_argument("--report-only", action="store_true", help="with --into: rebuild results.md and the sheet from the subfolders")
    ap.add_argument("--not-run", action="append", default=[], metavar="MODEL=REASON", help="with --report-only: add a skipped row")
    ap.add_argument("--dry-run", action="store_true", help="print what would run or be skipped; spend nothing")
    a = ap.parse_args(argv)
    if a.palette:  # fail before any run starts
        from brickmagination.palette import palette_for

        try:
            palette_for(None, a.palette)
        except (OSError, ValueError, KeyError) as e:
            ap.error(f"--palette: {e}")
    models = [m.strip() for m in a.models.split(",") if m.strip()] if a.models else default_models()
    items = plan(models)
    for m, why in items:
        print(f"{'would run ' if why is None else 'SKIP      '}{m}" + (f"  ({why})" if why else ""))
    if a.report_only:
        folder = Path(a.into)
        rows = load_rows(folder) + [{"model": x.split("=", 1)[0], "status": "skipped", "reason": x.split("=", 1)[1]}
                                    for x in a.not_run]
        print(write_results(folder, a.prompt, rows, [n.replace("=", ": ", 1) for n in a.note]))
        return 0
    if a.dry_run:
        return 0
    folder = Path(a.into) if a.into else Path(a.out) / f"{datetime.now():%Y%m%d-%H%M%S}-providers-{slugify(a.prompt)}"
    folder.mkdir(parents=True, exist_ok=True)
    rows, spent = (load_rows(folder) if a.into else []), 0.0
    done = {name(r) for r in rows}
    for m, why in items:
        if why is None and spent >= a.stop_spend:
            why = f"not run: estimated spend ${spent:.2f} reached the ${a.stop_spend:.2f} stop"
        if (f"{m} ({a.tag})" if a.tag else m) in done:
            rows = [r for r in rows if name(r) != (f"{m} ({a.tag})" if a.tag else m)]
        if why:
            rows.append({"model": m, "status": "skipped", "reason": why})
            continue
        t = time.time()
        r = run_one(m, a.prompt, folder, a.parts, a.max_cost, a.reasoning, a.max_total_tokens, a.tag, a.palette)
        spent += r.get("est_cost_capped_basis_usd") or r.get("est_cost_usd") or 0.0
        print(f"{m}: {r['status']} valid={r.get('valid')} parts={r.get('parts')} cost={_cost(r)} "
              f"{time.time() - t:.0f}s (estimated total ${spent:.2f})", file=sys.stderr)
        rows.append(r)
    if not a.no_report:
        print(write_results(folder, a.prompt, rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
