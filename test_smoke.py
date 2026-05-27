"""
Quick smoke test — runs the full pipeline headlessly to verify
the math backend and code generator work before launching the GUI.
"""
import sys, os, io

# Force UTF-8 output on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.solver  import RationalSolver
from core.codegen import generate_shader_code

solver = RationalSolver()

print("=" * 60)
print("  Rationalize.FX -- Smoke Test")
print("=" * 60)

result = solver.solve(
    expression_str="1 / sqrt(x^2 - x + 1)",
    x_min=0.5,
    x_max=5.0,
    degree=4,
    progress_callback=lambda msg: print(msg),
)

print("\n--- GENERATED SHADER CODE ---\n")
code = generate_shader_code(result)
print(code)

print("\n--- TEST PASSED ---")
print(f"  Max error : {result.max_abs_error:.6e}")
print(f"  RMS error : {result.rms_error:.6e}")
print(f"  Cond(A)   : {result.condition_num:.4e}")
