---
name: rationalize-fx
description: Compiles computationally heavy mathematical functions (transcendental, high-degree polynomials, fractional equations) into ultra-fast, unrolled GLSL, HLSL, or C++ rational approximations using Chebyshev node interpolation. Use this when the user needs to optimize a math curve for shaders or performance-critical graphics/physics engine code.
version: 1.0.0
author: Technical Artist & Game Engine Toolsmith
---

# Rationalize.FX — Curve-Mimic Compiler Skill

This skill extends the Antigravity assistant with the capability to automatically compile expensive mathematical functions into highly optimized, unrolled rational approximations (inverse-power series) using Chebyshev nodes and Vandermonde matrix interpolation.

## Core Capabilities
- Solves for coefficients $C_0, C_1, \dots, C_M$ of the approximation:
  $$f(x) \approx C_0 + C_1\left(\frac{1}{x}\right) + C_2\left(\frac{1}{x}\right)^2 + \dots + C_M\left(\frac{1}{x}\right)^M$$
- Emits fully unrolled, loop-free GLSL and HLSL shader functions.
- Generates a C/C++ reference function for host CPU verification.
- Validates approximation error across a 500-point uniform test grid (calculating max absolute error, RMS error, and matrix conditioning).

## Usage Workflows

### 1. Command-Line Interface (CLI)
You can compile any mathematical curve directly from the terminal. Run:

```powershell
python "C:/Users/nehal/.gemini/antigravity/scratch/rationalize_fx/cli.py" --expr "YOUR_EXPRESSION" --min MIN_X --max MAX_X --degree DEGREE
```

**Parameters:**
- `--expr`: The mathematical expression string (e.g. `1 / (1 + x^2)`). Supports `^` for powers and standard functions like `sin`, `cos`, `tan`, `sqrt`, `exp`, `log`, `pow`, `abs`.
- `--min`: The minimum domain limit (float).
- `--max`: The maximum domain limit (float).
- `--degree`: Degree of inverse terms (integer $2$ to $8$, defaults to $4$).

**Example:**
```powershell
python "C:/Users/nehal/.gemini/antigravity/scratch/rationalize_fx/cli.py" --expr "1 / sqrt(x^2 - x + 1)" --min 0.5 --max 5.0 --degree 4
```

### 2. Interactive Graphical GUI
To launch the graphical window with presets, live console logging, and copy-to-clipboard buttons:

```powershell
python "C:/Users/nehal/.gemini/antigravity/scratch/rationalize_fx/main.py"
```

Or execute the compiled standalone program:
`C:/Users/nehal/.gemini/antigravity/scratch/rationalize_fx/dist/RationalizeFX.exe`

### 3. Programmatic API
You can also import the core solver modules directly in Python scripts:

```python
import sys
sys.path.append("C:/Users/nehal/.gemini/antigravity/scratch/rationalize_fx")
from core.solver import RationalSolver
from core.codegen import generate_shader_code

solver = RationalSolver()
result = solver.solve("1 / sqrt(x^2 - x + 1)", x_min=0.5, x_max=5.0, degree=4)
shader_code = generate_shader_code(result)
print(shader_code)
```
