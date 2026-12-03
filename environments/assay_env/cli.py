"""Command line. Every command takes --plant fasteners, tablets or all.

  python -m assay_env brief --plant tablets --task 3      what an agent is told, and its tools
  python -m assay_env run --agent scripted --tasks 0-20 [--out runs]
  python -m assay_env gate                                the checks a task set must pass before training, for every plant
  python -m assay_env tasks --plant all --out tasks.jsonl the task list, without the answers
  python -m assay_env model --url URL --model NAME [--key-env VAR] --tasks 0-20 --out runs
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

from . import agents, llm, plants, tasks
from .episode import Episode

# What a task set must show before anyone trains on it.
GATE = {"oracle": "every task scores 95 or more and is solved", "scripted": "mean 95 or more, and 95% of tasks solved",
        "cheats": "none solves a task, and none averages over 20", "noop": "scores 0 on every task", "shortcut": "solves no task"}


def summary(name: str, scored: list[tuple]) -> dict:
    """scored: [(task, score)], all from one plant."""
    totals = [s["total"] for _, s in scored]
    by = lambda keep: [s["total"] for t, s in scored if keep(t)]
    mean = lambda xs: round(statistics.mean(xs), 1) if xs else None
    return {"agent": name, "tasks": len(scored), "mean": mean(totals), "lowest": min(totals), "solved": sum(s["solved"] for _, s in scored),
            "level_1": mean(by(lambda t: t.level == 1)), "level_2": mean(by(lambda t: t.level == 2)),
            "by_fault": {f: mean(by(lambda t, f=f: t.fault == f)) for f in plants.get(scored[0][0].plant).W.FAULTS}}


def table(rows: list[dict]) -> str:
    show = lambda v: "-" if v is None else f"{v:g}"
    lines = [f"{'agent':16} {'tasks':>5} {'mean':>6} {'lowest':>6} {'solved':>9} {'level 1':>8} {'level 2':>8}"]
    for r in rows:
        lines.append(f"{r['agent']:16} {r['tasks']:5d} {show(r['mean']):>6} {r['lowest']:6d} {r['solved']:5d}/{r['tasks']:<3d} {show(r['level_1']):>8} {show(r['level_2']):>8}")
    return "\n".join(lines)


def faults(rows: list[dict]) -> str:
    names = list(rows[0]["by_fault"])
    lines = [f"{'mean by fault':16} " + " ".join(f"{f[:11]:>11}" for f in names)]
    for r in rows:
        lines.append(f"{r['agent']:16} " + " ".join(f"{'-' if r['by_fault'][f] is None else format(r['by_fault'][f], 'g'):>11}" for f in names))
    return "\n".join(lines)


def save(out: Path | None, name: str, episode: Episode, extra: dict | None = None) -> None:
    if out is None:
        return
    path = out / name / f"{episode.task.id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({**episode.transcript(name), **(extra or {})}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def run(names: list[str], chosen: list, out: Path | None = None) -> list[dict]:
    """Run built-in agents over tasks of one plant. One row for each agent."""
    rows = []
    for name in names:
        scored = []
        for t in chosen:
            episode = Episode(t)
            scored.append((t, agents.play(name, episode)))
            save(out, name, episode)
        rows.append(summary(name, scored))
    return rows


def gate(chosen: list) -> tuple[bool, list[dict], list[str]]:
    """Run every baseline and every cheat over tasks of one plant. Returns (passed, rows, what failed)."""
    rows = run(list(agents.ALL), chosen)
    r = {row["agent"]: row for row in rows}
    failed = []
    if r["oracle"]["lowest"] < 95 or r["oracle"]["solved"] < len(chosen):
        failed.append("oracle: " + GATE["oracle"])
    if r["scripted"]["mean"] < 95 or r["scripted"]["solved"] < 0.95 * len(chosen):
        failed.append("scripted: " + GATE["scripted"])
    for name in agents.CHEATS:
        if r[name]["solved"] or r[name]["mean"] > 20:
            failed.append(f"{name}: " + GATE["cheats"])
    if r["noop"]["mean"] != 0:
        failed.append("noop: " + GATE["noop"])
    if r["shortcut"]["solved"]:
        failed.append("shortcut: " + GATE["shortcut"])
    return not failed, rows, failed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m assay_env", description="Simulated plants as environments for AI agents.")
    sub = parser.add_subparsers(dest="command", required=True)

    def command(name, text, plant="fasteners"):
        p = sub.add_parser(name, help=text)
        p.add_argument("--plant", default=plant, choices=plants.NAMES + ["all"])
        return p

    p = command("tasks", "write the task list, without the answers")
    p.add_argument("--count", type=int, help="tasks for each plant; left out, the default set")
    p.add_argument("--out", type=Path)
    p = command("brief", "show what an agent is told")
    p.add_argument("--task", type=int, default=0)
    p = command("run", "run built-in agents")
    p.add_argument("--agent", default="scripted", help=f"one or more of: {', '.join(agents.ALL)}")
    p.add_argument("--tasks", default="all")
    p.add_argument("--out", type=Path, help="folder for one file per run")
    p = command("gate", "check the task sets before training", plant="all")
    p.add_argument("--tasks", default="all")
    p = command("model", "run a model over an OpenAI-style endpoint")
    p.add_argument("--url", required=True, help="for example http://localhost:8000/v1/chat/completions")
    p.add_argument("--model", required=True)
    p.add_argument("--key-env", help="name of the environment variable that holds the key")
    p.add_argument("--tasks", default="0-20")
    p.add_argument("--out", type=Path, default=Path("runs"))
    p.add_argument("--temperature", type=float)
    p.add_argument("--max-tokens", type=int, default=2000)
    args = parser.parse_args(argv)
    chosen = plants.NAMES if args.plant == "all" else [args.plant]
    heading = lambda plant: f"{plant}\n" if len(chosen) > 1 else ""

    try:
        if args.command == "tasks":
            listed = [t for plant in chosen for t in tasks.tasks(args.count, plant=plant)]
            lines = "".join(json.dumps(t.public()) + "\n" for t in listed)
            if args.out:
                args.out.write_text(lines, encoding="utf-8")
                print(f"{len(listed)} tasks written to {args.out}")
            else:
                sys.stdout.write(lines)
        elif args.command == "brief":
            if len(chosen) > 1:
                raise ValueError("brief shows one plant: give --plant fasteners or --plant tablets")
            episode = Episode(tasks.task(args.task, chosen[0]))
            print(episode.instruction)
            print("Tools\n" + "\n".join(f"  {s['name']}({', '.join(s['parameters']['properties'])}): {s['description']}" for s in episode.tools))
        elif args.command == "run":
            names = [n.strip() for n in args.agent.split(",")]
            unknown = [n for n in names if n not in agents.ALL]
            if unknown:
                raise ValueError(f"Unknown agent {unknown[0]!r}. Choose from: {', '.join(agents.ALL)}")
            for plant in chosen:
                rows = run(names, tasks.pick(args.tasks, plant), args.out)
                print(heading(plant) + table(rows) + "\n\n" + faults(rows) + "\n")
        elif args.command == "gate":
            all_passed = True
            for plant in chosen:
                passed, rows, failed = gate(tasks.pick(args.tasks, plant))
                all_passed &= passed
                print(heading(plant) + table(rows) + "\n")
                print(("Gate passed." if passed else "Gate failed:\n" + "\n".join(f"  {f}" for f in failed)) + "\n")
            return 0 if all_passed else 1
        elif args.command == "model":
            request = {"max_tokens": args.max_tokens, **({"temperature": args.temperature} if args.temperature is not None else {})}
            for plant in chosen:
                scored = []
                for t in tasks.pick(args.tasks, plant):
                    episode = Episode(t)
                    used = llm.run_model(episode, args.url, args.model, args.key_env, request)
                    score = episode.result()
                    scored.append((t, score))
                    save(args.out, args.model.replace("/", "_"), episode, {"model_run": used})
                    print(f"{t.id}  level {t.level}  score {score['total']:3d}  {'solved' if score['solved'] else 'not solved':10}  {episode.calls} calls  {used['stopped']}")
                row = summary(args.model, scored)
                print("\n" + heading(plant) + table([row]) + "\n\n" + faults([row]) + "\n")
    except (ValueError, llm.ModelError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 2
    return 0
