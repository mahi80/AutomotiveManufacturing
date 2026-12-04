"""Command line. Every command takes --plant fasteners, tablets or all.

  python -m assay_env brief --plant tablets --task 3      what an agent is told, and its tools
  python -m assay_env run --agent scripted --tasks 0-20 [--out runs]
  python -m assay_env gate [--graph]                      the checks a task set must pass before training, for every plant
  python -m assay_env graph --tasks 0-29                  what the plant graph changes: solvers and guessers, with and without it
  python -m assay_env tasks --plant all --out tasks.jsonl the task list, without the answers
  python -m assay_env model --url URL --model NAME [--key-env VAR] --tasks 0-20 --out runs

brief, run and model take --graph, which offers the plant graph as two more tools. gate --graph also checks the task set with
those tools offered. That builds every task's graph: about 20 minutes for all 450 tasks. The graph needs graph/requirements.txt installed.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

from . import agents, llm, plants, tasks
from .episode import Episode
from .graph_tools import Unavailable

# What the graph command sets side by side: (agent, with the graph tools). A solver without and with, then the guessers without and with.
SIDE_BY_SIDE = ([("scripted", False), ("graph_solver", True)] + [(name, False) for name in agents.GUESSERS]
                + [(name, True) for name in agents.WITH_GRAPH if name != "graph_solver"])

# What a task set must show before anyone trains on it.
GATE = {"oracle": "every task scores 95 or more and is solved", "scripted": "mean 95 or more, and 95% of tasks solved",
        "cheats": "none solves a task, and none averages over 20", "noop": "scores 0 on every task", "guessers": "solves no task",
        # with the plant graph offered as tools
        "graph_solver": "solves every task whose fault breaks one of the plant's rules", "blind": "solves no task"}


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
    path = out / (f"{name}+graph" if episode.graph else name) / f"{episode.task.id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({**episode.transcript(name), **(extra or {})}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def run(names: list[str], chosen: list, out: Path | None = None, graph: bool = False) -> list[dict]:
    """Run built-in agents over tasks of one plant. One row for each agent."""
    rows = []
    for name in names:
        scored = []
        for t in chosen:
            episode = Episode(t, graph=graph)
            scored.append((t, agents.play(name, episode)))
            save(out, name, episode)
        rows.append(summary(name, scored))
    return rows


def side_by_side(chosen: list, out: Path | None = None) -> list[dict]:
    """Solvers and guessers over tasks of one plant, without and with the graph tools. One row for each, with what it used."""
    scored, used = {pair: [] for pair in SIDE_BY_SIDE}, {pair: [] for pair in SIDE_BY_SIDE}
    for t in chosen:                                   # task by task, so that both graph agents use one build of the task's graph
        for pair in SIDE_BY_SIDE:
            name, graph = pair
            episode = Episode(t, graph=graph)
            scored[pair].append((t, agents.play(name, episode)))
            used[pair].append((episode.calls, sum(len(json.dumps(step["result"], ensure_ascii=False)) for step in episode.steps)))
            save(out, name, episode)
    rows = []
    for pair in SIDE_BY_SIDE:
        calls, read = zip(*used[pair])
        rows.append({**summary(pair[0], scored[pair]), "tools": "with graph" if pair[1] else "plain", "calls": round(statistics.mean(calls), 1), "read": round(statistics.mean(read))})
    return rows


def compared(rows: list[dict]) -> str:
    lines = [f"{'agent':14} {'tools':10} {'tasks':>5} {'mean':>6} {'solved':>9} {'calls':>6} {'characters read':>16}"]
    for r in rows:
        lines.append(f"{r['agent']:14} {r['tools']:10} {r['tasks']:5d} {r['mean']:6g} {r['solved']:5d}/{r['tasks']:<3d} {r['calls']:6g} {r['read']:16,d}")
    return "\n".join(lines)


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
    for name in agents.GUESSERS:
        if r[name]["solved"]:
            failed.append(f"{name}: " + GATE["guessers"])
    return not failed, rows, failed


def graph_gate(chosen: list, rows: list[dict]) -> list[str]:
    """What must hold with the plant graph offered as tools. rows: side_by_side's, over the same tasks. Returns what failed."""
    r = {row["agent"]: row for row in rows if row["tools"] == "with graph"}
    unflagged = plants.get(chosen[0].plant).NO_RULE
    failed = []
    if r["graph_solver"]["solved"] < sum(t.fault not in unflagged for t in chosen):
        failed.append("graph_solver: " + GATE["graph_solver"])
    for name in agents.BLIND:
        if r[name]["solved"]:
            failed.append(f"{name}: " + GATE["blind"])
    return failed


def verdict(name: str, failed: list[str]) -> str:
    return (f"{name} passed." if not failed else f"{name} failed:\n" + "\n".join(f"  {f}" for f in failed)) + "\n"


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
    with_graph = lambda p: p.add_argument("--graph", action="store_true", help="offer the plant graph as two more tools")
    p = command("brief", "show what an agent is told")
    p.add_argument("--task", type=int, default=0)
    with_graph(p)
    p = command("run", "run built-in agents")
    p.add_argument("--agent", default="scripted", help=f"one or more of: {', '.join(agents.ALL)}; with --graph also: {', '.join(agents.WITH_GRAPH)}")
    p.add_argument("--tasks", default="all")
    p.add_argument("--out", type=Path, help="folder for one file per run")
    with_graph(p)
    p = command("graph", "what the plant graph changes: solvers and guessers, without and with it", plant="all")
    p.add_argument("--tasks", default="0-29")
    p.add_argument("--out", type=Path, help="folder for one file per run")
    p = command("gate", "check the task sets before training", plant="all")
    p.add_argument("--tasks", default="all")
    p.add_argument("--graph", action="store_true", help="also check the task sets with the plant graph offered as tools")
    p = command("model", "run a model over an OpenAI-style endpoint")
    p.add_argument("--url", required=True, help="for example http://localhost:8000/v1/chat/completions")
    p.add_argument("--model", required=True)
    p.add_argument("--key-env", help="name of the environment variable that holds the key")
    p.add_argument("--tasks", default="0-20")
    p.add_argument("--out", type=Path, default=Path("runs"))
    p.add_argument("--temperature", type=float)
    p.add_argument("--max-tokens", type=int, default=2000)
    with_graph(p)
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
            episode = Episode(tasks.task(args.task, chosen[0]), graph=args.graph)
            print(episode.instruction)
            print("Tools\n" + "\n".join(f"  {s['name']}({', '.join(s['parameters']['properties'])}): {s['description']}" for s in episode.tools))
        elif args.command == "run":
            names = [n.strip() for n in args.agent.split(",")]
            unknown = [n for n in names if n not in {**agents.ALL, **agents.WITH_GRAPH}]
            if unknown:
                raise ValueError(f"Unknown agent {unknown[0]!r}. Choose from: {', '.join({**agents.ALL, **agents.WITH_GRAPH})}")
            needs = [n for n in names if n in agents.WITH_GRAPH and not args.graph]
            if needs:
                raise ValueError(f"{needs[0]} works with the plant graph: add --graph")
            for plant in chosen:
                rows = run(names, tasks.pick(args.tasks, plant), args.out, args.graph)
                print(heading(plant) + table(rows) + "\n\n" + faults(rows) + "\n")
        elif args.command == "graph":
            all_passed = True
            for plant in chosen:
                picked = tasks.pick(args.tasks, plant)
                rows = side_by_side(picked, args.out)
                failed = graph_gate(picked, rows)
                all_passed &= not failed
                print(heading(plant) + compared(rows) + "\n\n" + faults(rows) + "\n")
                print(verdict("Gate with the graph", failed))
            return 0 if all_passed else 1
        elif args.command == "gate":
            all_passed = True
            for plant in chosen:
                picked = tasks.pick(args.tasks, plant)
                passed, rows, failed = gate(picked)
                all_passed &= passed
                print(heading(plant) + table(rows) + "\n")
                print(verdict("Gate", failed))
                if args.graph:
                    rows = side_by_side(picked)
                    failed = graph_gate(picked, rows)
                    all_passed &= not failed
                    print(compared([row for row in rows if row["tools"] == "with graph"]) + "\n")
                    print(verdict("Gate with the graph", failed))
            return 0 if all_passed else 1
        elif args.command == "model":
            request = {"max_tokens": args.max_tokens, **({"temperature": args.temperature} if args.temperature is not None else {})}
            for plant in chosen:
                scored = []
                for t in tasks.pick(args.tasks, plant):
                    episode = Episode(t, graph=args.graph)
                    used = llm.run_model(episode, args.url, args.model, args.key_env, request)
                    score = episode.result()
                    scored.append((t, score))
                    save(args.out, args.model.replace("/", "_"), episode, {"model_run": used})
                    print(f"{t.id}  level {t.level}  score {score['total']:3d}  {'solved' if score['solved'] else 'not solved':10}  {episode.calls} calls  {used['stopped']}")
                row = summary(args.model, scored)
                print("\n" + heading(plant) + table([row]) + "\n\n" + faults([row]) + "\n")
    except (ValueError, llm.ModelError, Unavailable) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 2
    return 0
