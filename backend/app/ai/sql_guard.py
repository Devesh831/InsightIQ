from dataclasses import dataclass

import sqlglot
from sqlglot import exp

MAX_ROWS = 200
ALLOWED_TABLES = {
    "customers", "products", "orders", "order_items", "payments",
    "marketing_campaigns", "inventory",
}
BLOCKED_COLUMNS = {"email", "first_name", "last_name"}
BLOCKED_FUNCTIONS = {
    "pg_sleep", "pg_read_file", "pg_read_binary_file", "pg_ls_dir", "pg_stat_file",
    "pg_terminate_backend", "pg_cancel_backend", "pg_reload_conf", "pg_notify",
    "pg_advisory_lock", "pg_advisory_xact_lock", "dblink", "dblink_exec", "lo_import",
    "lo_export", "nextval", "setval", "set_config", "readfile", "writefile", "load_extension",
}
BLOCKED_NODE_TYPES = {"Insert", "Update", "Delete", "Create", "Drop", "Alter", "Command", "Pragma", "Attach", "Detach", "TruncateTable", "Merge", "Copy", "Into"}


class SQLValidationError(ValueError):
    """The proposed SQL does not meet InsightIQ read-only query rules."""


@dataclass
class ValidatedQuery:
    sql: str
    row_limit: int
    added_limit: bool


def validate_read_only_sql(sql: str, max_rows: int = MAX_ROWS) -> ValidatedQuery:
    if not sql.strip():
        raise SQLValidationError("The generated SQL was empty.")
    try:
        statements = sqlglot.parse(sql, read="postgres")
    except sqlglot.errors.ParseError as exc:
        raise SQLValidationError(f"SQL could not be parsed: {exc}") from exc
    if len(statements) != 1 or statements[0] is None:
        raise SQLValidationError("Only one SQL statement is allowed.")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union)):
        raise SQLValidationError("Only read-only SELECT queries are allowed.")
    for node in tree.walk():
        if node.__class__.__name__ in BLOCKED_NODE_TYPES:
            raise SQLValidationError(f"Unsafe SQL operation rejected: {node.__class__.__name__}.")
        if isinstance(node, exp.Column) and node.name.lower() in BLOCKED_COLUMNS:
            raise SQLValidationError(f"Column '{node.name}' is restricted to protect customer privacy.")
        if isinstance(node, exp.Func):
            function_name = (node.name if isinstance(node, exp.Anonymous) else node.sql_name()).lower()
            if function_name in BLOCKED_FUNCTIONS:
                raise SQLValidationError(f"Function '{function_name}' is not allowed.")

    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        name = table.name.lower()
        if name in cte_names:
            continue
        if table.db or table.catalog:
            raise SQLValidationError("Cross-schema and cross-database references are not allowed.")
        if name not in ALLOWED_TABLES:
            raise SQLValidationError(f"Table '{name}' is not available to the assistant.")

    for star in tree.find_all(exp.Star):
        if star.find_ancestor(exp.Count) is None:
            raise SQLValidationError("Wildcard result columns are not allowed; select explicit columns.")

    current_limit = tree.args.get("limit")
    if current_limit is None:
        tree.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))
        added_limit = True
    else:
        try:
            requested = int(current_limit.expression.this)
        except (TypeError, ValueError):
            raise SQLValidationError("The row limit must be a positive integer literal.")
        if requested <= 0:
            raise SQLValidationError("The row limit must be greater than zero.")
        if requested > max_rows:
            current_limit.set("expression", exp.Literal.number(max_rows))
        added_limit = False
    return ValidatedQuery(sql=tree.sql(dialect="postgres"), row_limit=max_rows, added_limit=added_limit)
