"""AST validation for every query an agent wants to run. Parse, never regex."""
from __future__ import annotations

import sqlglot
from sqlglot import exp
from rdflib.plugins.sparql.parser import parseQuery

FORBIDDEN_SQL = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter, exp.Command,
                 exp.Merge, exp.TruncateTable, exp.Grant)


class QueryRejected(ValueError):
    pass


def validate_sql(sql: str, allowed_tables: set[str], max_rows: int = 5000, dialect: str = "duckdb") -> str:
    """Returns a safe SQL string (with a LIMIT) or raises QueryRejected."""
    try:
        trees = sqlglot.parse(sql, read=dialect)
    except sqlglot.errors.ParseError as e:
        raise QueryRejected(f"does not parse: {e}") from e
    if len(trees) != 1 or trees[0] is None:
        raise QueryRejected("exactly one statement allowed")
    tree = trees[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.With)) and not tree.find(exp.Select):
        raise QueryRejected("only SELECT is allowed")
    for node in tree.walk():
        if isinstance(node, FORBIDDEN_SQL):
            raise QueryRejected(f"{type(node).__name__} is not allowed")
    ctes = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for t in tree.find_all(exp.Table):
        name = t.name.lower()
        if name not in ctes and name not in {a.lower() for a in allowed_tables}:
            raise QueryRejected(f"table {t.name} is not in the allowed set")
    if isinstance(tree, exp.Select) and not tree.args.get("limit"):
        tree = tree.limit(max_rows)
    return tree.sql(dialect=dialect)


def validate_sparql(query: str) -> None:
    """Only SELECT/ASK, no SERVICE (federation) and no updates. Raises QueryRejected."""
    if any(w in query.upper() for w in ("INSERT", "DELETE", "LOAD", "CLEAR", "DROP", "CREATE")):
        # parseQuery only accepts queries; updates fail to parse, this gives a clearer message
        raise QueryRejected("SPARQL updates are not allowed")
    try:
        parsed = parseQuery(query)
    except Exception as e:  # pyparsing raises its own types
        raise QueryRejected(f"does not parse: {e}") from e
    kind = parsed[1].name
    if kind not in ("SelectQuery", "AskQuery"):
        raise QueryRejected(f"{kind} is not allowed")
    if "SERVICE" in query.upper():
        raise QueryRejected("SERVICE (federated query) is not allowed")
