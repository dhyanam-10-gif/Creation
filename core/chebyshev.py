"""
Rationalize.FX — Chebyshev Node Generator
==========================================
Generates M+1 Chebyshev nodes mapped to an arbitrary interval [a, b].

WHY CHEBYSHEV NODES?
---------------------
When fitting a polynomial (or rational function) through N+1 sample points,
the choice of WHERE to place those sample points profoundly affects the
interpolation error.  Using equally-spaced nodes leads to "Runge's phenomenon":
wild oscillations near the endpoints of the interval — especially dangerous for
GPU shaders where accuracy is critical.

Chebyshev nodes are the roots of the Chebyshev polynomial T_{N+1}(x).
They cluster near the endpoints of [-1, 1] and thin out in the middle, which
provably minimises the maximum interpolation error over the interval.

CANONICAL FORMULA (on [-1, 1]):
    x_k = cos( (2k + 1) / (2(N+1)) * pi ),   k = 0, 1, ..., N

AFFINE MAPPING to [a, b]:
    x_k^{[a,b]} = 0.5 * (a + b) + 0.5 * (b - a) * x_k

This ensures nodes in [a,b] inherit all the error-minimising properties
of the canonical Chebyshev nodes in [-1, 1].
"""

import math
import numpy as np
from typing import Tuple


def generate_chebyshev_nodes(
    n_nodes: int,
    x_min: float,
    x_max: float,
) -> np.ndarray:
    """
    Generate `n_nodes` Chebyshev nodes mapped to the interval [x_min, x_max].

    Parameters
    ----------
    n_nodes : int
        Total number of nodes (= degree M + 1, so we have M+1 equations for
        M+1 unknowns C_0 … C_M).
    x_min : float
        Left endpoint of the approximation domain.
    x_max : float
        Right endpoint of the approximation domain.

    Returns
    -------
    np.ndarray, shape (n_nodes,)
        Sorted array of Chebyshev nodes in ascending order within [x_min, x_max].

    Notes
    -----
    The nodes are returned in ascending order (smallest x first) to make
    the Vandermonde-style matrix rows monotonically ordered, which improves
    numerical stability of the subsequent linear solve.
    """
    if n_nodes < 2:
        raise ValueError("Need at least 2 nodes (degree M >= 1).")

    N = n_nodes - 1   # highest index k runs from 0 to N

    # -----------------------------------------------------------------------
    # Step 1:  Compute canonical Chebyshev nodes on [-1, 1]
    #
    #   x_k = cos( (2k + 1) / (2(N + 1)) * pi )   for k = 0 … N
    #
    # cos() maps k=0 → near +1, k=N → near -1, so we get descending order.
    # -----------------------------------------------------------------------
    k = np.arange(n_nodes)                    # k = 0, 1, 2, ..., N
    canonical = np.cos((2 * k + 1) / (2 * (N + 1)) * math.pi)

    # -----------------------------------------------------------------------
    # Step 2:  Affine mapping from [-1, 1]  →  [x_min, x_max]
    #
    #   mid    = (x_min + x_max) / 2    (centre of the interval)
    #   half   = (x_max - x_min) / 2    (half-width)
    #   node_i = mid + half * canonical_i
    #
    # This is the standard linear change of variables that preserves the
    # optimality of the Chebyshev distribution.
    # -----------------------------------------------------------------------
    mid  = 0.5 * (x_min + x_max)
    half = 0.5 * (x_max - x_min)
    nodes = mid + half * canonical

    # -----------------------------------------------------------------------
    # Step 3:  Sort ascending so the matrix is laid out in a natural order
    # -----------------------------------------------------------------------
    nodes.sort()

    return nodes


def get_node_info(nodes: np.ndarray, x_min: float, x_max: float) -> str:
    """
    Return a human-readable summary of the generated Chebyshev nodes.
    Used for display in the output console.
    """
    lines = [
        f"  Domain        : [{x_min}, {x_max}]",
        f"  Node count    : {len(nodes)}",
        f"  Node spacing  : non-uniform (Chebyshev-clustered at edges)",
        "",
        "  Node positions:",
    ]
    for i, x in enumerate(nodes):
        lines.append(f"    x[{i:2d}] = {x:.10f}")
    return "\n".join(lines)
