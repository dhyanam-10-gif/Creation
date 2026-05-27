"""
Rationalize.FX — Expression Parser
====================================
Converts a user-supplied string like "1 / sqrt(x^2 - x + 1)"
into a callable Python function f(x).

Security model:
  - We build a restricted namespace containing ONLY math functions.
  - Python builtins and __import__ are completely excluded.
  - The expression is compiled once (AST validation) then cached.
"""

import math
import ast
import operator
import re
from typing import Callable


# ---------------------------------------------------------------------------
# Whitelist of safe math names exposed to the expression evaluator
# ---------------------------------------------------------------------------
SAFE_MATH_NAMESPACE: dict = {
    # Constants
    "pi":   math.pi,
    "e":    math.e,
    "inf":  math.inf,
    "tau":  math.tau,

    # Trigonometric
    "sin":  math.sin,
    "cos":  math.cos,
    "tan":  math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "atan2": math.atan2,
    "sinh": math.sinh,
    "cosh": math.cosh,
    "tanh": math.tanh,

    # Powers & roots
    "sqrt": math.sqrt,
    "cbrt": lambda x: math.copysign(abs(x) ** (1 / 3), x),
    "pow":  math.pow,
    "exp":  math.exp,
    "log":  math.log,
    "log2": math.log2,
    "log10": math.log10,

    # Rounding / misc
    "abs":   abs,
    "floor": math.floor,
    "ceil":  math.ceil,
    "sign":  math.copysign,   # sign(1, x) returns ±1
    "fabs":  math.fabs,

    # Hypot
    "hypot": math.hypot,
}


# ---------------------------------------------------------------------------
# AST node whitelist — only these node types are allowed in the expression
# ---------------------------------------------------------------------------
# Python 3.13 renamed some operator nodes (e.g. ast.Mul → ast.Mult).
# We use getattr() with fallback to build a version-resilient whitelist.
def _get_ast(name: str):
    """Return an ast node class by name, or None if it doesn't exist."""
    return getattr(ast, name, None)

_ALLOWED_NODES = {
    n for n in [
        ast.Expression, ast.BoolOp, ast.BinOp, ast.UnaryOp,
        ast.Call, ast.Constant, ast.Name,
        # Arithmetic operators — try both old and new names
        ast.Add,
        _get_ast("Sub"),   _get_ast("Subtract"),
        _get_ast("Mul"),   _get_ast("Mult"),
        _get_ast("Div"),   _get_ast("Divide"),
        _get_ast("Pow"),
        _get_ast("Mod"),   _get_ast("Modulo"),
        _get_ast("FloorDiv"),
        # Unary
        _get_ast("USub"),  _get_ast("UAdd"),
        # Boolean / comparison
        _get_ast("And"),   _get_ast("Or"),    _get_ast("Not"),
        ast.Compare,
        _get_ast("Lt"),    _get_ast("LtE"),
        _get_ast("Gt"),    _get_ast("GtE"),
        _get_ast("Eq"),    _get_ast("NotEq"),
        ast.Load,
    ] if n is not None
}


def _validate_ast(tree: ast.AST) -> None:
    """
    Walk the AST and raise ValueError if any forbidden node type is found.
    This prevents code-injection attacks (imports, attribute access, etc.).
    """
    for node in ast.walk(tree):
        if type(node) not in _ALLOWED_NODES:
            raise ValueError(
                f"Forbidden expression node: {type(node).__name__}. "
                f"Only math expressions are allowed."
            )
        # Block attribute access entirely (e.g. os.system)
        if isinstance(node, ast.Attribute):
            raise ValueError("Attribute access is not allowed in expressions.")


def _preprocess_expression(expr: str) -> str:
    """
    Normalise common mathematical notations to valid Python:
      - '^' exponentiation → '**'
      - implicit multiplication: '2x' → '2*x'  (best-effort)
    """
    # Replace caret with Python power operator
    expr = expr.replace("^", "**")

    # Insert * for implicit multiplication patterns like:
    #   digit directly followed by letter:  2x → 2*x
    #   closing paren followed by opening:  )(  → )*(
    #   closing paren followed by digit:    )2  → )*2
    expr = re.sub(r"(\d)([a-zA-Z(])", r"\1*\2", expr)
    expr = re.sub(r"(\))(\d)", r"\1*\2", expr)
    expr = re.sub(r"(\))([a-zA-Z(])", r"\1*\2", expr)

    return expr.strip()


def parse_expression(expression_str: str) -> Callable[[float], float]:
    """
    Parse and validate a mathematical expression string.

    Parameters
    ----------
    expression_str : str
        The user-supplied math expression, e.g. "1 / sqrt(x**2 - x + 1)"

    Returns
    -------
    Callable[[float], float]
        A function f(x) that evaluates the expression for a given x.

    Raises
    ------
    ValueError
        If the expression contains illegal constructs or fails to compile.
    SyntaxError
        If the expression is syntactically invalid Python.
    """
    if not expression_str or not expression_str.strip():
        raise ValueError("Expression cannot be empty.")

    # Step 1 — Pre-process to handle ^ and implicit multiplication
    clean_expr = _preprocess_expression(expression_str)

    # Step 2 — Compile to AST (parse stage, no execution yet)
    try:
        tree = ast.parse(clean_expr, mode="eval")
    except SyntaxError as e:
        raise SyntaxError(f"Invalid syntax in expression: {e}") from e

    # Step 3 — Validate that AST contains only safe nodes
    _validate_ast(tree)

    # Step 4 — Compile the AST to a code object
    code = compile(tree, filename="<rationalize_fx_expr>", mode="eval")

    # Step 5 — Build the restricted execution namespace (no builtins!)
    namespace = {**SAFE_MATH_NAMESPACE, "__builtins__": {}}

    def f(x: float) -> float:
        """Evaluate the parsed expression at x."""
        local_ns = {**namespace, "x": float(x)}
        return eval(code, local_ns)   # noqa: S307 — namespace is sandboxed

    # Attach metadata for debugging / display
    f.__doc__ = f"f(x) = {expression_str}"
    f._source = expression_str       # type: ignore[attr-defined]
    f._compiled = clean_expr         # type: ignore[attr-defined]

    return f


def validate_domain(x_min: float, x_max: float) -> None:
    """
    Sanity-check the user-supplied domain.

    Raises ValueError for degenerate or reversed intervals.
    """
    if x_min >= x_max:
        raise ValueError(
            f"Domain error: Min X ({x_min}) must be strictly less than Max X ({x_max})."
        )
    if abs(x_max - x_min) < 1e-12:
        raise ValueError("Domain is too small (nearly zero width). "
                         "Expand [Min X, Max X].")
