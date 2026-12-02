"""The commands.

    python -m intake demo --serve                 test files of two demo plants, read in memory, with the review page
    python -m intake samples --out demo           only write the test files
    python -m intake run FOLDER --plant CODE --profile profiles/kit.yaml --codebook codebooks/demo-1.yaml
    python -m intake serve                        the review page on the records in the database
    python -m intake export --out outbox          write the approved coded copies: the only thing that leaves
    python -m intake schemas --out schemas        JSON Schema of the standard records
    python -m intake ocr-check --ocr FILE         have the vision model read a scan whose content is known, and compare

Scans and photos are read only when a run is given --ocr FILE, the plant's settings for a vision model. The page images
go to that model as they are, so it must be a model the plant accepts for its raw records.

The database is MongoDB at --db (default mongodb://localhost:27017/assay_intake, or the ASSAY_INTAKE_DB variable).
--db memory:// keeps everything in memory for one command: for the demo and the tests.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import difflib

from . import ocr, pipeline, readers, samples
from .extract import Extractor, load_profile
from .records import TYPES, json_schemas
from .store import DEFAULT_DB, Store

HERE = Path(__file__).resolve().parents[1]
DEMO = {"DEMO-1": ("profiles/kit.yaml", "codebooks/demo-1.yaml"), "DEMO-2": ("profiles/demo-2.yaml", "codebooks/demo-2.yaml")}


def _store(args) -> Store:
    try:
        return Store(args.db, Path(args.data))
    except Exception as problem:                                     # no server, wrong address, no rights
        raise SystemExit(f"No database at {args.db} ({type(problem).__name__}). Start MongoDB (docker compose up -d in intake/), "
                         "give its address with --db, or use --db memory:// to try things out.")


def _report(summary: dict) -> None:
    print(f"\n{summary['plant']}: {summary['files']} files in {summary['folder']}")
    for key, value in summary.items():
        if key not in ("plant", "folder", "at", "files", "model") and value:
            print(f"  {value:>5}  {key}")
    if summary.get("model"):
        print(f"  scans and photos were read by {summary['model']}")


def _engine(args):
    return ocr.load(Path(args.ocr)) if getattr(args, "ocr", None) else None


def ocr_check(engine, folder: Path) -> tuple[list[dict], dict]:
    """Have the model read the demo scan, a report whose content is known, and compare field by field.

    Returns the comparison, and what the reading took. Nothing is stored: this is a test of the model, not a run.
    """
    world = samples.world()
    folder.mkdir(parents=True, exist_ok=True)
    scan = folder / samples.SCAN
    samples.write_scan(world, scan)
    pages = ocr.PageReader(engine, None, "check")
    document = readers.read(scan, pages)
    drafts, parts = Extractor(load_profile(HERE / "profiles" / "demo-2.yaml")).read(document)
    draft = next((d for d in drafts if d.kind == "nonconformance"), None)
    if draft is None:
        raise ValueError(f"The transcription was not recognised as a non-conformance report: {parts[0]['why']}")
    data = TYPES["nonconformance"].model(**draft.data).model_dump(mode="json")
    unsure = {note["path"] for note in draft.fields if note["doubt"] and "unsure" in note["doubt"]}
    rows = []
    for name, expected in samples.scan_facts(world).items():
        got = data.get(name)
        a, b = " ".join(str(expected).split()).casefold(), " ".join(str(got).split()).casefold()
        ratio = difflib.SequenceMatcher(None, a, b).ratio()
        verdict = "same" if a == b else f"close ({ratio:.2f})" if isinstance(expected, str) and len(a) > 30 and ratio >= 0.9 else "DIFFERS"
        rows.append({"field": name, "expected": expected, "read": got, "verdict": verdict, "unsure": name in unsure})
    return rows, {"scan": str(scan), "pages": pages.sent, "tokens in": pages.usage["in"], "tokens out": pages.usage["out"]}


def _serve(store: Store, args) -> None:
    import uvicorn
    from .web import create_app
    print(f"\nReview page: http://{args.host}:{args.port}   (Ctrl+C stops it)")
    uvicorn.run(create_app(store, args.reviewer), host=args.host, port=args.port, log_level="warning")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m intake", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p, db_default=os.environ.get("ASSAY_INTAKE_DB", DEFAULT_DB)):
        p.add_argument("--db", default=db_default, help="MongoDB address, or memory://")
        p.add_argument("--data", default="data", help="folder where the originals are kept (default: data)")

    def serving(p):
        p.add_argument("--host", default="127.0.0.1", help="address to listen on (default: this machine only)")
        p.add_argument("--port", type=int, default=8000)
        p.add_argument("--reviewer", default=os.environ.get("USER") or os.environ.get("USERNAME") or "reviewer", help="the name written next to every correction and approval")

    OCR = "the plant's settings for a vision model; with it, scans and photos are sent to that model and read"

    p = sub.add_parser("demo", help="write test files for two demo plants, read them, print what happened")
    common(p, "memory://")
    serving(p)
    p.add_argument("--out", default="demo", help="folder for the test files (default: demo)")
    p.add_argument("--serve", action="store_true", help="then open the review page on the result")
    p.add_argument("--ocr", default=None, help=OCR)

    p = sub.add_parser("ocr-check", help="have the vision model read a scan whose content is known, and compare")
    p.add_argument("--ocr", required=True, help="the settings for the vision model to test")
    p.add_argument("--out", default="demo/ocr-check", help="folder for the scan that is sent (default: demo/ocr-check)")

    p = sub.add_parser("samples", help="write the test files only")
    p.add_argument("--out", default="demo")

    p = sub.add_parser("run", help="read every file under a folder for one plant")
    common(p)
    p.add_argument("folder")
    p.add_argument("--plant", required=True, help="the plant's code")
    p.add_argument("--profile", required=True, help="the plant's profile: its labels mapped to the standard records")
    p.add_argument("--codebook", required=True, help="the plant's code book: what to code before anything leaves")
    p.add_argument("--ocr", default=None, help=OCR)

    p = sub.add_parser("serve", help="the review page")
    common(p)
    serving(p)

    p = sub.add_parser("export", help="write the approved coded copies")
    common(p)
    p.add_argument("--out", required=True)
    p.add_argument("--plant", default=None)

    p = sub.add_parser("schemas", help="write the JSON Schema of every standard record")
    p.add_argument("--out", default=None, help="folder to write to; without it the schemas are printed")

    args = parser.parse_args(argv)
    try:
        return _do(args)
    except (ValueError, FileNotFoundError) as problem:                # a wrong folder, profile, code book or OCR settings
        raise SystemExit(f"Stopped: {problem}")
    except readers.Parked as parked:                                  # the OCR check could not get a reading
        raise SystemExit(f"Stopped: {parked.reason}")


def _do(args) -> int:
    if args.command == "samples":
        for plant, folder in samples.write(Path(args.out)).items():
            print(f"{plant}: {folder}")
    elif args.command == "schemas":
        schemas = json_schemas()
        if args.out:
            Path(args.out).mkdir(parents=True, exist_ok=True)
            for name, schema in schemas.items():
                (Path(args.out) / f"{name}.schema.json").write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
            print(f"{len(schemas)} schemas written to {args.out}")
        else:
            print(json.dumps(schemas, indent=2))
    elif args.command == "demo":
        if args.data == "data":
            args.data = str(Path(args.out) / "data")
        store, engine = _store(args), _engine(args)
        for plant, folder in samples.write(Path(args.out)).items():
            profile, codebook = DEMO[plant]
            _report(pipeline.run(folder, plant, HERE / profile, HERE / codebook, store, ocr=engine))
        if args.serve:
            _serve(store, args)
        elif args.db.startswith("memory://"):
            print("\nRead in memory, so the result is gone now. Add --serve to look at it, or --db with a MongoDB address to keep it.")
    elif args.command == "run":
        _report(pipeline.run(Path(args.folder), args.plant, Path(args.profile), Path(args.codebook), _store(args), ocr=_engine(args)))
    elif args.command == "ocr-check":
        engine = _engine(args)
        print(f"Sending one page, a scan of a made-up report, to {engine.name}")
        rows, took = ocr_check(engine, Path(args.out))
        width = max(len(str(r["expected"])[:44]) for r in rows)
        for r in rows:
            print(f"  {r['field']:18} {str(r['expected'])[:44]:{width}}  {str(r['read'])[:44]:{width}}  {r['verdict']}{'  (marked unsure by the model)' if r['unsure'] else ''}")
        good = sum(1 for r in rows if r["verdict"] != "DIFFERS")
        print(f"{good} of {len(rows)} fields the same or close. Tokens: {took['tokens in'] or 'not reported'} in, {took['tokens out'] or 'not reported'} out. The scan: {took['scan']}")
        return 0 if good == len(rows) else 1
    elif args.command == "serve":
        if args.db.startswith("memory://"):
            raise SystemExit("A database in memory is empty at every start. Use `demo --serve`, or give a MongoDB address with --db.")
        _serve(_store(args), args)
    elif args.command == "export":
        for key, value in pipeline.export(_store(args), Path(args.out), args.plant).items():
            print(f"{value}  {key}" if key != "folder" else f"written to {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
