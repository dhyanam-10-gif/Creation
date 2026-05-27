"""
Rationalize.FX — Command Line Interface
========================================
Exposes the math compiler backend via a CLI tool for automation and AI agent plugins.

Usage:
    python cli.py --expr "1 / sqrt(x^2 - x + 1)" --min 0.5 --max 5.0 --degree 4
"""

import argparse
import sys
import os
import io

# Force UTF-8 encoding on standard streams to support unicode symbols in math output
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.solver import RationalSolver
from core.codegen import generate_shader_code

def main():
    parser = argparse.ArgumentParser(description="Rationalize.FX — Math Curve Compiler CLI")
    parser.add_argument("--expr", type=str, required=True, help="Math expression string, e.g. 'sin(x)/x'")
    parser.add_argument("--min", type=float, required=True, help="Minimum X value of domain")
    parser.add_argument("--max", type=float, required=True, help="Maximum X value of domain")
    parser.add_argument("--degree", type=int, default=4, choices=range(2, 9), help="Degree M of polynomial (2 to 8)")
    
    args = parser.parse_args()
    
    try:
        solver = RationalSolver()
        result = solver.solve(
            expression_str=args.expr,
            x_min=args.min,
            x_max=args.max,
            degree=args.degree,
            progress_callback=None
        )
        
        # Output only the generated shader code
        print(generate_shader_code(result))
        
    except Exception as e:
        print(f"Error during compilation: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
