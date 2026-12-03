"""Ask a graph one of the questions in queries/. Each file states its question and what to give it."""
from __future__ import annotations

from datetime import datetime, timedelta

from rdflib import Graph, Literal
from rdflib.namespace import XSD

from . import QUERIES


def names() -> list[str]:
    return sorted(p.stem for p in QUERIES.glob("*.rq"))


def question(name: str) -> str:
    """The question a query answers: the first comment line of its file."""
    return (QUERIES / f"{name}.rq").read_text(encoding="utf-8").splitlines()[0].lstrip("# ")


def ask(g: Graph, name: str, **given) -> list[dict]:
    """Rows of plain values. A column with nothing in it is left out of its row."""
    text = (QUERIES / f"{name}.rq").read_text(encoding="utf-8")
    rows = g.query(text, initBindings={k: _term(v) for k, v in given.items()})
    return [{str(var): _plain(row[var]) for var in rows.vars if row[var] is not None} for row in rows]


def _term(value):
    if isinstance(value, timedelta):
        return Literal(f"PT{round(value.total_seconds() / 60)}M", datatype=XSD.dayTimeDuration)
    if isinstance(value, datetime):
        return Literal(value.isoformat(), datatype=XSD.dateTime)
    return value if hasattr(value, "n3") else Literal(value)


def _plain(term):
    value = term.toPython() if hasattr(term, "toPython") else term
    if hasattr(value, "as_tuple"):                      # a decimal: show it as the plant wrote it
        return int(value) if value == value.to_integral_value() else float(value)
    return value
