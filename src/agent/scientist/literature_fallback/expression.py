"""Strict arithmetic and Boolean expressions for bibliographic screening rules."""

import ast
import math
import operator
from functools import lru_cache

_VARIABLES = frozenset(
    {
        "initial",
        "initial_se",
        "revised",
        "revised_se",
        "gate_gain",
        "gate_se",
        "audit_gain",
        "audit_se",
    }
)
_BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul}
_COMPARE = {
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
}
_FUNCTIONS = {"abs": (abs, 1), "min": (min, 2), "max": (max, 2)}
_UNKNOWN = object()  # A number whose value is unavailable during static checking.


def _number(value):
    try:
        if type(value) in (int, float) and math.isfinite(value):
            return value
    except OverflowError:
        pass
    raise ValueError("expected a finite real number")


def _boolean(value):
    if type(value) is not bool:
        raise ValueError("expected a Boolean expression")
    return value


def _numeric_call(fn, *args):
    if any(type(arg) is bool for arg in args):
        raise ValueError("Boolean arithmetic is not allowed")
    if _UNKNOWN in args:
        return _UNKNOWN
    try:
        return _number(fn(*args))
    except OverflowError as exc:
        raise ValueError("numeric overflow") from exc


def _interpret(node, values):
    def visit(child):
        return _interpret(child, values)

    if isinstance(node, ast.Constant):
        return _number(node.value)
    if isinstance(node, ast.Name) and node.id in _VARIABLES:
        if values is None:
            return _UNKNOWN
        if node.id not in values:
            raise ValueError("missing variable: " + node.id)
        return values[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        return _numeric_call(_BINARY[type(node.op)], visit(node.left), visit(node.right))
    if isinstance(node, ast.UnaryOp):
        if isinstance(node.op, ast.Not):
            return not _boolean(visit(node.operand))
        if isinstance(node.op, (ast.UAdd, ast.USub)):
            fn = operator.pos if isinstance(node.op, ast.UAdd) else operator.neg
            return _numeric_call(fn, visit(node.operand))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.func.id in _FUNCTIONS:
            fn, arity = _FUNCTIONS[node.func.id]
            if not node.keywords and len(node.args) == arity:
                return _numeric_call(fn, *(visit(arg) for arg in node.args))
    if isinstance(node, ast.Compare) and all(type(op) in _COMPARE for op in node.ops):
        terms = [visit(node.left), *(visit(part) for part in node.comparators)]
        if any(type(term) is bool for term in terms):
            raise ValueError("comparisons require numeric operands")
        if _UNKNOWN in terms:
            return False  # Only the Boolean type matters during static checking.
        return all(_COMPARE[type(op)](a, b) for op, a, b in zip(node.ops, terms, terms[1:]))
    if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
        # Validate both branches, including any missing or non-finite inputs.
        parts = [_boolean(visit(part)) for part in node.values]
        return all(parts) if isinstance(node.op, ast.And) else any(parts)
    raise ValueError("unsupported expression")


@lru_cache(maxsize=64)
def _parse(expr):
    try:
        tree = ast.parse(expr.strip(), mode="eval")
    except (SyntaxError, RecursionError, OverflowError) as exc:
        raise ValueError("invalid expression syntax") from exc
    if sum(1 for _ in ast.walk(tree)) > 120:
        raise ValueError("expression exceeds 120 AST nodes")
    _boolean(_interpret(tree.body, None))
    return tree.body


def _rule(expr):
    if type(expr) is not str or len(expr) > 1000 or not expr.isascii() or "#" in expr:
        raise ValueError("expected a single ASCII expression of at most 1000 characters")
    return _parse(expr)


def check(expr: str) -> None:
    """Validate the complete expression without requiring observations."""
    _rule(expr)


def decide(expr: str, values: dict[str, float]) -> bool:
    """Apply the rule after validating all inputs and all Boolean branches."""
    root = _rule(expr)
    if type(values) is not dict:
        raise ValueError("expected a mapping of numeric observations")
    clean = {}
    for key, value in values.items():
        if type(key) is not str or key not in _VARIABLES:
            raise ValueError("unknown variable")
        clean[key] = _number(value)
    return _boolean(_interpret(root, clean))
