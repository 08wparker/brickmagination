"""Review rounds: a finished run is measured (review.py), the build model revises it, and a round is kept only if
the engine says valid AND the measured scores improve. Otherwise the previous version stays.

The revision uses agent.Run unchanged (same tools, budget lines, transcript). Because Run.run builds its own first
message from `prompt`, `brief` and `image`, the revision brief (current script, review text) travels in `prompt`
and the current renders in `image`. Everything lands in <run>/refine_NN/ and <run>/refine_result.json.
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from . import agent
from .engine import run_build_script
from .providers import Provider, ProviderError, cap_mult, estimate_cost, make_provider
from .review import improved, review

VIEWS = ("front", "back", "left", "top")


def _revision_message(run, subject: str, script: str, text: str, max_parts: int, brief: dict) -> str:
    from .palette import summary

    return (
        f"REVISE an existing, valid build of: {subject}\n\n"
        "Below are the brief, a measured review of the current build, and its script. The attached image shows the "
        "current model from front, back, left and top. Fix the worst problems with the smallest changes that work; do "
        "not redesign what is already good. Your revision is only kept if it is valid AND the measured scores improve "
        f"without any getting materially worse, so do not trade one problem for another. Part cap: at most {max_parts} "
        "parts; merging many 1x1 parts into larger ones is welcome.\n\n"
        f"Palette:\n{summary(run.palette)}\n\nBrief:\n{json.dumps(brief, indent=1)}\n\n"
        f"Budget for this revision: {run.limits_text()}. Every tool result ends with a [budget: ...] line. If the run "
        "ends on a limit, your last valid build is kept.\n\n"
        f"MEASURED REVIEW:\n{text}\n\nCURRENT build.py:\n```python\n{script}\n```\n\n"
        "Start from this script: call write_build with the full revised script (it may reuse most of it).")


def _renders(mpd: Path, rdir: Path) -> tuple[str, bytes] | None:
    done = []
    for a in VIEWS:
        png = rdir / "renders" / f"before_{a}.png"
        try:
            agent.render(mpd, png, a)
            done.append((a, png))
        except RuntimeError:
            continue
    return ("image/png", agent.sheet(done)) if done else None


def refine(run_dir, model: str = "gemini-4-hydrogen", rounds: int = 2, *, provider: Provider | None = None,
           max_parts: int | None = None, palette: str | Path | None = None, round_cost: float = 1.0, budget: float = 2.0, max_turns: int = 12,
           max_total_tokens: int = 400_000, wall_clock: float = 900, min_severity: float = 0.3) -> dict:
    run_dir = Path(run_dir)
    brief = json.loads((run_dir / "brief.json").read_text()) if (run_dir / "brief.json").exists() else {}
    prompt = (run_dir / "prompt.txt").read_text() if (run_dir / "prompt.txt").exists() else ""
    # The palette the run was built under (its palette.json) stays in force; --palette replaces it.
    from .palette import load_palette, palette_for, pieces_available, write_palette_data

    if palette is not None:
        pdata = palette_for(None, palette)
        write_palette_data(run_dir / "palette.json", pdata)
    elif (run_dir / "palette.json").exists():
        pdata = load_palette(run_dir / "palette.json")
    else:
        pdata = palette_for(None)
    max_parts = max_parts or agent.cap_from_brief(brief, limit=pieces_available(pdata))
    subject = brief.get("subject") or prompt or "the model"
    provider = provider or make_provider(model)
    out = {"model": model, "rounds": [], "budget_usd": budget, "round_cost_cap_usd": round_cost, "spent_usd": 0.0,
           "part_cap": max_parts}
    before = review(run_dir, brief, cap=max_parts)
    out["initial"] = {"scores": before.scores, "parts": before.measures["parts"]["count"],
                      "cap_hit": before.measures["parts"]["count"] == max_parts}
    spent = 0.0
    for n in range(1, rounds + 1):
        rec: dict = {"round": n, "scores_before": before.scores, "accepted": False}
        out["rounds"].append(rec)
        left = budget - spent
        problems = [f for f in before.findings if f.severity >= min_severity]
        if not problems:
            rec["reason"] = "nothing at or above the severity threshold to fix"
            break
        if left < 0.05:
            rec["reason"] = f"refine budget used up (${spent:.2f} of ${budget:.2f})"
            break
        rdir = run_dir / f"refine_{n:02d}"
        rdir.mkdir(exist_ok=True)
        for f in ("palette.json", "brief.json", "prompt.txt"):
            if (run_dir / f).exists():
                shutil.copy(run_dir / f, rdir / f)
        script = (run_dir / "build.py").read_text()
        (rdir / "previous_build.py").write_text(script)
        (rdir / "review_before.txt").write_text(before.to_text())
        img = _renders(run_dir / "model.mpd", rdir) if (run_dir / "model.mpd").exists() else None
        cost_cap = min(round_cost, left)
        t0 = time.time()
        run = agent.Run(provider, subject, rdir, image=img,
                        max_parts=max_parts, palette=pdata, max_turns=max_turns, max_cost=cost_cap, max_total_tokens=max_total_tokens,
                        wall_clock=wall_clock, model=model)
        stop, error = "error", ""
        try:
            stop = run.run(brief, first_message=_revision_message(run, subject, script, before.to_text(), max_parts, brief))
        except ProviderError as e:
            error = str(e)[:500]
        finally:
            run.transcript.close()
        cost = estimate_cost(model, run.tin, run.tout, cap_mult(model))
        spent += cost or 0.0
        rec.update({"stop_reason": stop, "turns": run.turns, "versions": run.s.version, "cost_usd": cost,
                    "seconds": round(time.time() - t0, 1)})
        if error:
            rec["error"] = error
        best = run.s.best
        if not best:
            rec["reason"] = "no valid build produced"
            continue
        (rdir / "build.py").write_text(best["script"])
        shutil.copy(best["mpd"], rdir / "model.mpd")
        after = review(rdir, brief, cap=max_parts)
        valid = agent.is_valid(best["report"], max_parts) and after.meta.get("engine_ok") is not False
        better = improved(before, after)
        rec.update({"scores_after": after.scores, "parts_after": after.measures["parts"]["count"],
                    "cap_hit_after": after.measures["parts"]["count"] == max_parts, "valid": valid, "improved": better,
                    "accepted": bool(valid and better)})
        (rdir / "review_after.txt").write_text(after.to_text())
        if rec["accepted"]:
            shutil.copy(rdir / "build.py", run_dir / "build.py")
            shutil.copy(rdir / "model.mpd", run_dir / "model.mpd")
            try:
                agent.render(run_dir / "model.mpd", run_dir / "final_home.png", "home")
            except RuntimeError:
                pass
            before = after
            rec["reason"] = "accepted"
        else:
            rec["reason"] = "not valid" if not valid else "scores did not improve (or one got worse); previous version kept"
    out["spent_usd"] = round(spent, 4)
    out["final"] = {"scores": before.scores, "parts": before.measures["parts"]["count"],
                    "cap_hit": before.measures["parts"]["count"] == max_parts,
                    "accepted_rounds": sum(r["accepted"] for r in out["rounds"])}
    (run_dir / "refine_result.json").write_text(json.dumps(out, indent=1, default=str))
    return out
