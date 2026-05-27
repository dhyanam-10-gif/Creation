# Rationalize.FX — The Curve-Mimic Compiler

A standalone, local-first engine utility and Antigravity Skill that compiles computationally heavy mathematical expressions into ultra-fast, unrolled GLSL/HLSL shader functions using Chebyshev nodes and Vandermonde matrix interpolation.

## Features
- **Chebyshev Node Interpolation:** Automatically clusters sample nodes near the endpoints of the domain to prevent Runge's phenomenon (edge-wobble).
- **Matrix Solver:** Builds and solves a Vandermonde-style system in $u = 1/x$ via O(M³) LU decomposition (fully offline).
- **Optimal Shader Code Gen:** Generates loop-free, fully unrolled shader scripts. Supports `rcp()` and `mad()` fused multiply-add operations for HLSL, and standard exponentiation for GLSL.
- **Dark-Theme GUI Panel:** Interactive tkinter dashboard with presets, error-metric diagnostics, and copy-to-clipboard capabilities.
- **CLI Interface:** Easily script or integrate the solver into build pipelines.
- **Antigravity Skill Ready:** Instantly extends the context of Antigravity AI agents to compile curves dynamically.

---

## Directory Structure
- `main.py`: Entry point for launching the graphical GUI.
- `cli.py`: CLI compiler command utility.
- `requirements.txt`: Standard requirements (numpy).
- `core/`: Math solvers, expression parsing, and code-generation backend.
- `ui/`: Python Tkinter styling and layout files.
- `skills/`: The Antigravity Skill integration configuration (`SKILL.md`).

---

## Setup & Running

### Requirements
- Python 3.10+
- numpy

### Installation
```bash
pip install -r requirements.txt
```

### Running the GUI
```bash
python main.py
```

### Using the CLI
```bash
python cli.py --expr "1 / sqrt(x^2 - x + 1)" --min 0.5 --max 5.0 --degree 4
```

---

## Antigravity Skill Integration
This repository is packaged as an **Agent Skill**. 

### Global Installation
Copy the `skills/rationalize-fx` folder into your global settings directory:
`~/.gemini/antigravity/skills/`

### Workspace (Project) Installation
Copy the `skills/rationalize-fx` folder into your project's workspace directory:
`.agent/skills/`

Once installed, your Antigravity agent will automatically recognize math optimization queries and run this compiler backend to generate shader outputs for you.
