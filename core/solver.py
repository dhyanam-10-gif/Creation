"""
Rationalize.FX — Rational Approximation Solver
===============================================
Builds and solves the linear system that finds the best-fit coefficients
for the inverse-power rational approximation:

    f(x) ≈ C_0 + C_1*(1/x) + C_2*(1/x)^2 + ... + C_M*(1/x)^M

This is a Vandermonde-style system, but in the variable u = 1/x.

MATRIX CONSTRUCTION
--------------------
Given M+1 Chebyshev sample nodes  x_0, x_1, ..., x_M  and the
approximation basis  {1, x^{-1}, x^{-2}, ..., x^{-M}}, the interpolation
conditions are:

    C_0  +  C_1/x_i  +  C_2/x_i^2  + ... + C_M/x_i^M  =  f(x_i)

for each i = 0 … M.  Written as a matrix equation:

    A · c = b

where:
    A[i, j] = (1/x_i)^j       (M+1) × (M+1) Vandermonde in u = 1/x
    b[i]    = f(x_i)           right-hand side: exact function values
    c[j]    = C_j              UNKNOWNS: the approximation coefficients

NUMERICAL APPROACH
------------------
We use numpy.linalg.solve() which implements LAPACK's dgesv() routine —
an LU factorisation with partial pivoting.  This is O((M+1)³) but since
M ≤ 8 the matrices are tiny (≤ 9×9) and the solve is essentially free.

The condition number κ(A) is logged so the user can detect if the chosen
domain or degree leads to a poorly conditioned system.
"""

import numpy as np
from typing import Callable, Tuple
from dataclasses import dataclass

from .parser import parse_expression, validate_domain
from .chebyshev import generate_chebyshev_nodes, get_node_info


# ---------------------------------------------------------------------------
# Result container
# ---------------------------------------------------------------------------

@dataclass
class SolverResult:
    """All outputs from a successful solve, bundled for the code generator."""
    coefficients:   np.ndarray      # C_0 … C_M  (shape: M+1,)
    degree:         int             # M
    x_min:          float
    x_max:          float
    nodes:          np.ndarray      # Chebyshev x-values used
    f_values:       np.ndarray      # f(x_i) at each node
    matrix_A:       np.ndarray      # The (M+1)×(M+1) Vandermonde matrix
    condition_num:  float           # κ(A) — diagnostic
    max_abs_error:  float           # max |f(x) - approx(x)| sampled on 500 pts
    rms_error:      float           # RMS error on the 500-point test grid
    expression_str: str             # Original user expression


# ---------------------------------------------------------------------------
# Core Solver
# ---------------------------------------------------------------------------

class RationalSolver:
    """
    Encapsulates the full solve pipeline:
      parse → generate nodes → build matrix → solve → validate
    """

    # Number of uniform test points used for error reporting (NOT interpolation)
    _N_TEST_PTS = 500

    def solve(
        self,
        expression_str: str,
        x_min: float,
        x_max: float,
        degree: int,
        progress_callback: Callable[[str], None] | None = None,
    ) -> SolverResult:
        """
        Run the full compilation pipeline.

        Parameters
        ----------
        expression_str : str
            The user's math expression, e.g. "1 / sqrt(x^2 - x + 1)"
        x_min, x_max : float
            Approximation domain endpoints.
        degree : int
            M — number of inverse-power terms (2 to 8).
            The system will have M+1 unknowns.
        progress_callback : callable, optional
            Called with status strings so the UI can update a log window.

        Returns
        -------
        SolverResult
        """
        def log(msg: str) -> None:
            if progress_callback:
                progress_callback(msg)

        # ── 1.  Parse & validate ────────────────────────────────────────────
        log("► [1/5] Parsing expression...")
        validate_domain(x_min, x_max)
        f = parse_expression(expression_str)
        log(f"       f(x)  = {expression_str}")
        log(f"       Domain = [{x_min}, {x_max}],  Degree M = {degree}")

        # ── 2.  Generate Chebyshev nodes ────────────────────────────────────
        n_nodes = degree + 1      # M+1 nodes give M+1 equations for M+1 unknowns
        log(f"\n► [2/5] Generating {n_nodes} Chebyshev nodes...")
        nodes = generate_chebyshev_nodes(n_nodes, x_min, x_max)
        log(get_node_info(nodes, x_min, x_max))

        # ── 3.  Build the Vandermonde-in-(1/x) matrix ───────────────────────
        log("\n► [3/5] Building linear system  A · c = b ...")
        A, b = self._build_system(f, nodes, degree, log)

        # ── 4.  Solve the linear system ─────────────────────────────────────
        log("\n► [4/5] Solving via LU factorisation (LAPACK dgesv)...")
        coeffs, cond = self._solve_system(A, b, log)

        # ── 5.  Compute approximation error on a dense test grid ────────────
        log("\n► [5/5] Validating accuracy on dense test grid...")
        max_err, rms_err = self._compute_error(f, coeffs, x_min, x_max, degree, log)

        log("\n✔  Compilation complete.\n")

        return SolverResult(
            coefficients   = coeffs,
            degree         = degree,
            x_min          = x_min,
            x_max          = x_max,
            nodes          = nodes,
            f_values       = b,
            matrix_A       = A,
            condition_num  = cond,
            max_abs_error  = max_err,
            rms_error      = rms_err,
            expression_str = expression_str,
        )

    # -----------------------------------------------------------------------
    # Private helpers
    # -----------------------------------------------------------------------

    def _build_system(
        self,
        f: Callable[[float], float],
        nodes: np.ndarray,
        degree: int,
        log: Callable[[str], None],
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Construct the (M+1) × (M+1) Vandermonde matrix A and RHS vector b.

        Matrix layout — row i corresponds to sample node x_i:

            A[i, 0] = 1               =  (1/x_i)^0
            A[i, 1] = 1/x_i          =  (1/x_i)^1
            A[i, 2] = 1/x_i^2        =  (1/x_i)^2
              ...
            A[i, M] = 1/x_i^M        =  (1/x_i)^M

        The j-th column therefore spans the j-th basis function across all nodes.
        """
        n = degree + 1   # matrix size

        A = np.zeros((n, n), dtype=np.float64)
        b = np.zeros(n,      dtype=np.float64)

        log("       Row | Node x_i         | f(x_i)")
        log("       " + "-" * 50)

        for i, xi in enumerate(nodes):
            # Compute the inverse once; raise to successive powers for each column
            # This is slightly more numerically robust than calling (1/xi)**j
            # directly for high powers.
            u_i = 1.0 / xi                   # u_i = 1/x_i

            for j in range(n):
                # A[i, j] = u_i^j
                # j == 0 → 1  (constant term, always well-defined)
                # j >= 1 → (1/x_i)^j
                A[i, j] = u_i ** j

            # Evaluate the target function at node x_i
            b[i] = f(xi)

            log(f"       {i:3d}  | x = {xi:+.8f}  | f = {b[i]:+.8e}")

        # Log the full matrix for transparency
        log("\n       Vandermonde matrix A  (rows = nodes, cols = powers of 1/x):")
        for i in range(n):
            row_str = "  ".join(f"{A[i, j]:+.5e}" for j in range(n))
            log(f"       [{row_str}]")

        log(f"\n       RHS vector b = f(x_i):")
        log("       [" + "  ".join(f"{bi:+.5e}" for bi in b) + "]")

        return A, b

    def _solve_system(
        self,
        A: np.ndarray,
        b: np.ndarray,
        log: Callable[[str], None],
    ) -> Tuple[np.ndarray, float]:
        """
        Solve A·c = b using numpy's LU factorisation.

        Returns (coefficients, condition_number).
        The condition number κ(A) measures how sensitive the solution is to
        small perturbations. κ < 1e6 is generally fine; κ > 1e12 indicates
        the system is nearly singular and the result may be unreliable.
        """
        # Condition number via singular value decomposition of A.
        # numpy.linalg.cond() defaults to 2-norm condition.
        cond = float(np.linalg.cond(A))
        log(f"       Condition number κ(A) = {cond:.4e}")

        if cond > 1e12:
            log("  ⚠  WARNING: Very high condition number! "
                "Results may be numerically unstable.")
            log("       Try a smaller domain or a different degree M.")
        elif cond > 1e6:
            log("  ⚠  NOTE: Moderate condition number. "
                "Slight loss of precision expected near domain edges.")
        else:
            log(f"       System is well-conditioned ✔")

        # Solve  A·c = b
        # numpy uses LAPACK's dgesv: Gaussian elimination with partial pivoting
        coeffs = np.linalg.solve(A, b)

        log("\n       Solution vector c = [C_0, C_1, ..., C_M]:")
        for j, cj in enumerate(coeffs):
            log(f"         C[{j}] = {cj:+.15e}")

        return coeffs, cond

    def _compute_error(
        self,
        f: Callable[[float], float],
        coeffs: np.ndarray,
        x_min: float,
        x_max: float,
        degree: int,
        log: Callable[[str], None],
    ) -> Tuple[float, float]:
        """
        Sample both f(x) and the rational approximation on N_TEST_PTS
        uniformly-spaced points and compute max absolute and RMS errors.

        NOTE: This deliberately avoids the Chebyshev nodes (already exact at
        those by construction) to get an honest estimate of interpolation error
        between nodes.
        """
        xs = np.linspace(x_min, x_max, self._N_TEST_PTS)

        # Evaluate exact function — filter out any domain errors
        exact = []
        approx_vals = []

        for x in xs:
            try:
                fx = f(x)
                # Compute rational approximation at x
                u = 1.0 / x
                approx = sum(coeffs[j] * (u ** j) for j in range(degree + 1))
                exact.append(fx)
                approx_vals.append(approx)
            except (ZeroDivisionError, ValueError, OverflowError):
                # Skip undefined points (e.g. x=0 in the domain)
                pass

        if not exact:
            log("  ⚠  Could not compute error: function undefined on test grid.")
            return float("nan"), float("nan")

        exact_arr  = np.array(exact,       dtype=np.float64)
        approx_arr = np.array(approx_vals, dtype=np.float64)
        errors     = np.abs(exact_arr - approx_arr)

        max_err = float(np.max(errors))
        rms_err = float(np.sqrt(np.mean(errors ** 2)))

        log(f"       Test points : {len(exact)} (uniform grid, excluding singularities)")
        log(f"       Max |error| : {max_err:.6e}")
        log(f"       RMS error   : {rms_err:.6e}")

        return max_err, rms_err
