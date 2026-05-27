"""
Rationalize.FX — Main Editor Window
=====================================
A dockable-style standalone editor window built with tkinter.
Provides a developer-friendly dark-theme UI panel matching the spec:

  ┌──────────────────────────────────────────────┐
  │  🔬 Rationalize.FX  — Curve-Mimic Compiler   │
  ├──────────────────────────────────────────────┤
  │  Target Function ─────────────────────────── │
  │  [ f(x) = ________________________________ ] │
  │                                              │
  │  Domain ────────────────────────────────── │
  │  Min X [ _______ ]   Max X [ _______ ]      │
  │                                              │
  │  Performance Target (Degree M) ───────────── │
  │  2 ────────[●]───────────────── 8            │
  │            M = 4                             │
  │                                              │
  │  [ ▶  COMPILE  ]  [ 💾 Copy GLSL ]  [ ⟳ Reset ] │
  │                                              │
  │  ── Output Console ───────────────────────── │
  │  ┌──────────────────────────────────────────┐│
  │  │ scrollable read-only log                 ││
  │  └──────────────────────────────────────────┘│
  └──────────────────────────────────────────────┘

Key features:
  - 100% offline / local-first (no network calls)
  - Compile runs on a background thread so the UI stays responsive
  - Copy-to-clipboard for the generated shader code
  - "Save .glsl" dialog to export the file directly
  - Preset function buttons for common game-dev expressions
  - Live degree-label update on slider drag
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import threading
import traceback
import sys
import os

# Make sure the project root is importable when running directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.solver  import RationalSolver
from core.codegen import generate_shader_code, generate_c_reference


# ──────────────────────────────────────────────────────────────────────────────
# Colour palette — dark theme "Shader Slate"
# ──────────────────────────────────────────────────────────────────────────────
PALETTE = {
    "bg_dark":      "#0D1117",   # deepest background
    "bg_panel":     "#161B22",   # card / panel background
    "bg_input":     "#1C2128",   # input field background
    "bg_console":   "#0A0E14",   # output console background
    "accent":       "#58A6FF",   # primary accent — electric blue
    "accent_hot":   "#79C0FF",   # hover state
    "accent_green": "#3FB950",   # success / compile button
    "accent_green2":"#56D364",   # hover for compile button
    "accent_amber": "#D29922",   # warnings
    "accent_red":   "#F85149",   # errors
    "text_primary": "#E6EDF3",   # main readable text
    "text_muted":   "#8B949E",   # labels, hints
    "text_code":    "#A5D6FF",   # code / numeric output
    "border":       "#30363D",   # subtle borders
    "highlight":    "#1F6FEB",   # selection highlight
}

FONT_MONO   = ("Consolas", 10)
FONT_MONO_L = ("Consolas", 11)
FONT_LABEL  = ("Segoe UI", 9)
FONT_LABEL_B= ("Segoe UI", 9, "bold")
FONT_TITLE  = ("Segoe UI", 14, "bold")
FONT_SUB    = ("Segoe UI", 10)
FONT_BTN    = ("Segoe UI", 9, "bold")

# ──────────────────────────────────────────────────────────────────────────────
# Preset functions for quick testing
# ──────────────────────────────────────────────────────────────────────────────
PRESETS = [
    ("Inverse Sqrt",   "1 / sqrt(x^2 - x + 1)",         "0.5",  "5.0",  "4"),
    ("Fresnel Approx", "pow((1 - x) / (1 + x), 2)",      "0.01", "1.0",  "5"),
    ("Attenuation",    "1 / (1 + 2*x + x^2)",            "0.1",  "10.0", "4"),
    ("GGX NDF peak",   "1 / (x^4 + 0.001)",              "0.01", "2.0",  "6"),
    ("Exp falloff",    "exp(-x) / sqrt(x)",               "0.1",  "5.0",  "3"),
    ("Signed Inv",     "sin(x) / x",                     "0.5",  "6.0",  "5"),
]


# ──────────────────────────────────────────────────────────────────────────────
# Main Window Class
# ──────────────────────────────────────────────────────────────────────────────
class RationalizeFXWindow:
    """Main dockable editor window for Rationalize.FX."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self._solver = RationalSolver()
        self._last_result = None        # Holds the last SolverResult
        self._compile_thread = None     # Background compile thread

        self._setup_window()
        self._build_ui()
        self._apply_styles()
        self._log_banner()

    # ── Window setup ─────────────────────────────────────────────────────────

    def _setup_window(self) -> None:
        self.root.title("Rationalize.FX  —  Curve-Mimic Compiler")
        self.root.geometry("920x820")
        self.root.minsize(760, 640)
        self.root.configure(bg=PALETTE["bg_dark"])

        # Window icon (unicode fallback)
        try:
            self.root.iconbitmap(default="")
        except Exception:
            pass

        # Allow graceful close
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── UI Construction ───────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        """Lay out all widgets in the main window."""

        # ── Top title bar ────────────────────────────────────────────────────
        title_frame = tk.Frame(self.root, bg=PALETTE["bg_dark"], pady=6)
        title_frame.pack(fill=tk.X, padx=16, pady=(12, 0))

        tk.Label(
            title_frame,
            text="🔬  Rationalize.FX",
            font=FONT_TITLE,
            fg=PALETTE["accent"],
            bg=PALETTE["bg_dark"],
        ).pack(side=tk.LEFT)

        tk.Label(
            title_frame,
            text=" — Curve-Mimic Compiler",
            font=FONT_SUB,
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_dark"],
        ).pack(side=tk.LEFT, pady=4)

        tk.Label(
            title_frame,
            text="v1.0  •  Local-First  •  GPU-Ready",
            font=FONT_LABEL,
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_dark"],
        ).pack(side=tk.RIGHT, pady=4)

        # Horizontal separator
        tk.Frame(self.root, height=1, bg=PALETTE["border"]).pack(fill=tk.X, padx=0, pady=8)

        # ── Main content area (scrollable inner frame) ───────────────────────
        main_canvas = tk.Canvas(
            self.root, bg=PALETTE["bg_dark"],
            highlightthickness=0, bd=0
        )
        main_canvas.pack(fill=tk.BOTH, expand=False, padx=16)

        content = tk.Frame(main_canvas, bg=PALETTE["bg_dark"])
        content.pack(fill=tk.X)

        # ── Panel 1: Target Function ─────────────────────────────────────────
        self._build_function_panel(content)

        # ── Panel 2: Domain + Degree ─────────────────────────────────────────
        domain_row = tk.Frame(content, bg=PALETTE["bg_dark"])
        domain_row.pack(fill=tk.X, pady=(0, 8))

        self._build_domain_panel(domain_row)
        self._build_degree_panel(domain_row)

        # ── Panel 3: Presets ─────────────────────────────────────────────────
        self._build_presets_panel(content)

        # ── Action buttons ───────────────────────────────────────────────────
        self._build_action_bar(content)

        # ── Output console ───────────────────────────────────────────────────
        self._build_console(content)

        # Status bar at the bottom
        self._build_status_bar()

    def _card(self, parent, title: str) -> tk.Frame:
        """Helper: create a styled card panel with a label."""
        outer = tk.Frame(parent, bg=PALETTE["border"], bd=0)
        outer.pack(fill=tk.X, pady=(0, 10), padx=0)

        inner = tk.Frame(outer, bg=PALETTE["bg_panel"], bd=0)
        inner.pack(fill=tk.X, padx=1, pady=1)

        header = tk.Frame(inner, bg=PALETTE["bg_panel"], pady=4)
        header.pack(fill=tk.X, padx=12, pady=(8, 0))
        tk.Label(
            header,
            text=title,
            font=FONT_LABEL_B,
            fg=PALETTE["accent"],
            bg=PALETTE["bg_panel"],
        ).pack(side=tk.LEFT)

        body = tk.Frame(inner, bg=PALETTE["bg_panel"])
        body.pack(fill=tk.X, padx=12, pady=(4, 12))
        return body

    def _build_function_panel(self, parent) -> None:
        body = self._card(parent, "⟨ƒ⟩  Target Function")

        tk.Label(
            body,
            text="f(x) =",
            font=FONT_MONO_L,
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_panel"],
        ).pack(side=tk.LEFT, padx=(0, 8))

        self._fn_var = tk.StringVar(value="1 / sqrt(x^2 - x + 1)")
        self._fn_entry = tk.Entry(
            body,
            textvariable=self._fn_var,
            font=FONT_MONO_L,
            bg=PALETTE["bg_input"],
            fg=PALETTE["text_code"],
            insertbackground=PALETTE["accent"],
            relief=tk.FLAT,
            bd=0,
        )
        self._fn_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=6, padx=(0, 4))

        # Bind Enter key to compile
        self._fn_entry.bind("<Return>", lambda _: self._on_compile())

    def _build_domain_panel(self, parent) -> None:
        body = self._card(parent, "📐  Domain  [Min X, Max X]")
        parent.columnconfigure(0, weight=1)

        row = tk.Frame(body, bg=PALETTE["bg_panel"])
        row.pack(fill=tk.X)

        for label_text, default, attr in [
            ("Min X", "0.5",  "_xmin_var"),
            ("Max X", "5.0",  "_xmax_var"),
        ]:
            tk.Label(row, text=label_text, font=FONT_LABEL, fg=PALETTE["text_muted"],
                     bg=PALETTE["bg_panel"], width=6, anchor=tk.E).pack(side=tk.LEFT, padx=(0, 4))
            var = tk.StringVar(value=default)
            setattr(self, attr, var)
            entry = tk.Entry(
                row, textvariable=var, width=9,
                font=FONT_MONO, bg=PALETTE["bg_input"], fg=PALETTE["text_code"],
                insertbackground=PALETTE["accent"], relief=tk.FLAT, bd=0,
            )
            entry.pack(side=tk.LEFT, ipady=5, padx=(0, 18))

    def _build_degree_panel(self, parent) -> None:
        body = self._card(parent, "⚡  Performance Target  (Degree M)")

        slider_row = tk.Frame(body, bg=PALETTE["bg_panel"])
        slider_row.pack(fill=tk.X)

        tk.Label(slider_row, text="2", font=FONT_MONO, fg=PALETTE["text_muted"],
                 bg=PALETTE["bg_panel"]).pack(side=tk.LEFT)

        self._degree_var = tk.IntVar(value=4)
        self._slider = ttk.Scale(
            slider_row,
            from_=2, to=8,
            orient=tk.HORIZONTAL,
            variable=self._degree_var,
            command=self._on_slider_change,
        )
        self._slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=8)

        tk.Label(slider_row, text="8", font=FONT_MONO, fg=PALETTE["text_muted"],
                 bg=PALETTE["bg_panel"]).pack(side=tk.LEFT)

        self._degree_label = tk.Label(
            body,
            text="M = 4  (5 coefficients)",
            font=FONT_LABEL_B,
            fg=PALETTE["accent_hot"],
            bg=PALETTE["bg_panel"],
        )
        self._degree_label.pack(anchor=tk.W, pady=(4, 0))

    def _build_presets_panel(self, parent) -> None:
        body = self._card(parent, "📚  Quick Presets")

        row = tk.Frame(body, bg=PALETTE["bg_panel"])
        row.pack(fill=tk.X)

        for name, fn, xmin, xmax, deg in PRESETS:
            btn = tk.Button(
                row,
                text=name,
                font=FONT_LABEL,
                bg=PALETTE["bg_input"],
                fg=PALETTE["text_muted"],
                activebackground=PALETTE["highlight"],
                activeforeground=PALETTE["text_primary"],
                relief=tk.FLAT,
                bd=0,
                padx=10,
                pady=4,
                cursor="hand2",
                command=lambda f=fn, a=xmin, b=xmax, d=deg: self._apply_preset(f, a, b, d),
            )
            btn.pack(side=tk.LEFT, padx=(0, 6))
            self._bind_hover(btn,
                hover_bg=PALETTE["highlight"], hover_fg=PALETTE["text_primary"],
                normal_bg=PALETTE["bg_input"], normal_fg=PALETTE["text_muted"])

    def _build_action_bar(self, parent) -> None:
        bar = tk.Frame(parent, bg=PALETTE["bg_dark"], pady=4)
        bar.pack(fill=tk.X, pady=(0, 8))

        # ── COMPILE ──────────────────────────────────────────────────────────
        self._compile_btn = tk.Button(
            bar,
            text="▶  COMPILE",
            font=("Segoe UI", 11, "bold"),
            bg=PALETTE["accent_green"],
            fg="#000000",
            activebackground=PALETTE["accent_green2"],
            activeforeground="#000000",
            relief=tk.FLAT, bd=0, padx=24, pady=10,
            cursor="hand2",
            command=self._on_compile,
        )
        self._compile_btn.pack(side=tk.LEFT, padx=(0, 10))
        self._bind_hover(self._compile_btn,
            hover_bg=PALETTE["accent_green2"], hover_fg="#000000",
            normal_bg=PALETTE["accent_green"], normal_fg="#000000")

        # ── Copy GLSL ─────────────────────────────────────────────────────────
        self._copy_btn = tk.Button(
            bar,
            text="📋  Copy GLSL",
            font=FONT_BTN,
            bg=PALETTE["bg_input"],
            fg=PALETTE["accent"],
            activebackground=PALETTE["highlight"],
            activeforeground=PALETTE["text_primary"],
            relief=tk.FLAT, bd=0, padx=14, pady=10,
            cursor="hand2",
            state=tk.DISABLED,
            command=self._on_copy,
        )
        self._copy_btn.pack(side=tk.LEFT, padx=(0, 6))

        # ── Save .glsl ────────────────────────────────────────────────────────
        self._save_btn = tk.Button(
            bar,
            text="💾  Save .glsl",
            font=FONT_BTN,
            bg=PALETTE["bg_input"],
            fg=PALETTE["accent"],
            activebackground=PALETTE["highlight"],
            activeforeground=PALETTE["text_primary"],
            relief=tk.FLAT, bd=0, padx=14, pady=10,
            cursor="hand2",
            state=tk.DISABLED,
            command=self._on_save,
        )
        self._save_btn.pack(side=tk.LEFT, padx=(0, 6))

        # ── Copy C ref ────────────────────────────────────────────────────────
        self._copy_c_btn = tk.Button(
            bar,
            text="🖥  Copy C/C++",
            font=FONT_BTN,
            bg=PALETTE["bg_input"],
            fg=PALETTE["text_muted"],
            activebackground=PALETTE["highlight"],
            activeforeground=PALETTE["text_primary"],
            relief=tk.FLAT, bd=0, padx=14, pady=10,
            cursor="hand2",
            state=tk.DISABLED,
            command=self._on_copy_c,
        )
        self._copy_c_btn.pack(side=tk.LEFT, padx=(0, 6))

        # ── Reset ─────────────────────────────────────────────────────────────
        self._reset_btn = tk.Button(
            bar,
            text="⟳  Reset",
            font=FONT_BTN,
            bg=PALETTE["bg_input"],
            fg=PALETTE["text_muted"],
            activebackground=PALETTE["accent_red"],
            activeforeground=PALETTE["text_primary"],
            relief=tk.FLAT, bd=0, padx=14, pady=10,
            cursor="hand2",
            command=self._on_reset,
        )
        self._reset_btn.pack(side=tk.RIGHT)

    def _build_console(self, parent) -> None:
        # Label + copy hint
        console_header = tk.Frame(parent, bg=PALETTE["bg_dark"])
        console_header.pack(fill=tk.X, pady=(0, 4))
        tk.Label(
            console_header,
            text="📟  Output Console",
            font=FONT_LABEL_B,
            fg=PALETTE["text_muted"],
            bg=PALETTE["bg_dark"],
        ).pack(side=tk.LEFT)

        tk.Label(
            console_header,
            text="[read-only]",
            font=FONT_LABEL,
            fg=PALETTE["border"],
            bg=PALETTE["bg_dark"],
        ).pack(side=tk.LEFT, padx=8)

        # Scrolled text widget
        console_frame = tk.Frame(parent, bg=PALETTE["border"], bd=0)
        console_frame.pack(fill=tk.BOTH, expand=True)

        self._console = scrolledtext.ScrolledText(
            console_frame,
            font=FONT_MONO,
            bg=PALETTE["bg_console"],
            fg=PALETTE["text_primary"],
            insertbackground=PALETTE["accent"],
            selectbackground=PALETTE["highlight"],
            relief=tk.FLAT,
            bd=0,
            state=tk.DISABLED,
            wrap=tk.NONE,            # horizontal scroll for long lines
            padx=10,
            pady=10,
        )
        self._console.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)

        # Horizontal scrollbar
        h_scroll = tk.Scrollbar(
            self._console, orient=tk.HORIZONTAL,
            command=self._console.xview,
            bg=PALETTE["bg_panel"],
        )
        self._console.configure(xscrollcommand=h_scroll.set)

        # Colour tags for syntax highlighting in the console
        self._console.tag_config("header",  foreground=PALETTE["accent"],      font=FONT_MONO)
        self._console.tag_config("step",    foreground=PALETTE["accent_hot"],  font=FONT_MONO)
        self._console.tag_config("ok",      foreground=PALETTE["accent_green"],font=FONT_MONO)
        self._console.tag_config("warn",    foreground=PALETTE["accent_amber"],font=FONT_MONO)
        self._console.tag_config("error",   foreground=PALETTE["accent_red"],  font=FONT_MONO)
        self._console.tag_config("code",    foreground=PALETTE["text_code"],   font=FONT_MONO)
        self._console.tag_config("muted",   foreground=PALETTE["text_muted"],  font=FONT_MONO)

    def _build_status_bar(self) -> None:
        status_frame = tk.Frame(self.root, bg=PALETTE["border"], height=28)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)

        inner = tk.Frame(status_frame, bg=PALETTE["bg_panel"], height=26)
        inner.pack(fill=tk.X, padx=1, pady=(0, 1))

        self._status_var = tk.StringVar(value="Ready  •  Enter a function and press COMPILE")
        self._progress_var = tk.StringVar(value="")

        tk.Label(inner, textvariable=self._status_var, font=FONT_LABEL,
                 fg=PALETTE["text_muted"], bg=PALETTE["bg_panel"],
                 anchor=tk.W).pack(side=tk.LEFT, padx=10, fill=tk.Y)

        tk.Label(inner, textvariable=self._progress_var, font=FONT_LABEL,
                 fg=PALETTE["accent_green"], bg=PALETTE["bg_panel"],
                 anchor=tk.E).pack(side=tk.RIGHT, padx=10, fill=tk.Y)

    # ── Styles ────────────────────────────────────────────────────────────────

    def _apply_styles(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Horizontal.TScale",
            background=PALETTE["bg_panel"],
            troughcolor=PALETTE["bg_input"],
            sliderthickness=16,
            sliderrelief=tk.FLAT,
        )
        style.map("Horizontal.TScale",
            background=[("active", PALETTE["bg_panel"])],
        )

    # ── Event Handlers ────────────────────────────────────────────────────────

    def _on_slider_change(self, value: str) -> None:
        """Round the float slider value to nearest int and update label."""
        m = int(round(float(value)))
        self._degree_var.set(m)
        self._degree_label.config(text=f"M = {m}  ({m + 1} coefficients)")

    def _apply_preset(self, fn: str, xmin: str, xmax: str, deg: str) -> None:
        self._fn_var.set(fn)
        self._xmin_var.set(xmin)
        self._xmax_var.set(xmax)
        m = int(deg)
        self._degree_var.set(m)
        self._degree_label.config(text=f"M = {m}  ({m + 1} coefficients)")
        self._log_clear()
        self._log_banner()
        self._set_status(f"Preset loaded: f(x) = {fn}")

    def _on_compile(self) -> None:
        """Validate inputs and launch compile on a background thread."""
        if self._compile_thread and self._compile_thread.is_alive():
            self._set_status("⏳ Compilation already running…", warning=True)
            return

        # Read and validate inputs
        fn_str = self._fn_var.get().strip()
        if not fn_str:
            messagebox.showerror("Input Error", "Please enter a function expression.")
            return

        try:
            x_min = float(self._xmin_var.get())
            x_max = float(self._xmax_var.get())
        except ValueError:
            messagebox.showerror("Input Error", "Min X and Max X must be valid numbers.")
            return

        degree = int(self._degree_var.get())

        # Disable compile button and launch background thread
        self._compile_btn.config(state=tk.DISABLED, text="⏳ Compiling…")
        self._copy_btn.config(state=tk.DISABLED)
        self._save_btn.config(state=tk.DISABLED)
        self._copy_c_btn.config(state=tk.DISABLED)
        self._log_clear()
        self._set_status("Compiling…", working=True)

        self._compile_thread = threading.Thread(
            target=self._compile_worker,
            args=(fn_str, x_min, x_max, degree),
            daemon=True,
        )
        self._compile_thread.start()

    def _compile_worker(self, fn_str: str, x_min: float, x_max: float, degree: int) -> None:
        """Background worker — runs the full solve pipeline off the UI thread."""
        try:
            result = self._solver.solve(
                expression_str=fn_str,
                x_min=x_min,
                x_max=x_max,
                degree=degree,
                progress_callback=self._thread_safe_log,
            )
            self._last_result = result

            # Generate shader code
            shader_code = generate_shader_code(result)
            self._last_shader_code = shader_code

            # Emit the shader code into the console
            self._thread_safe_log("\n" + "═" * 66)
            self._thread_safe_log("  GENERATED SHADER CODE")
            self._thread_safe_log("═" * 66)
            for line in shader_code.split("\n"):
                self._thread_safe_log(line, tag="code")
            self._thread_safe_log("═" * 66 + "\n")

            # Signal success back on UI thread
            self.root.after(0, self._on_compile_success)

        except Exception as exc:
            tb = traceback.format_exc()
            self.root.after(0, self._on_compile_error, str(exc), tb)

    def _on_compile_success(self) -> None:
        """Called on UI thread after successful compilation."""
        self._compile_btn.config(state=tk.NORMAL, text="▶  COMPILE")
        self._copy_btn.config(state=tk.NORMAL)
        self._save_btn.config(state=tk.NORMAL)
        self._copy_c_btn.config(state=tk.NORMAL)
        r = self._last_result
        self._set_status(
            f"✔  Done  |  Max error: {r.max_abs_error:.3e}  |  RMS: {r.rms_error:.3e}"
        )
        self._progress_var.set("✔  Compiled")

    def _on_compile_error(self, msg: str, traceback_str: str) -> None:
        """Called on UI thread when compilation throws an exception."""
        self._compile_btn.config(state=tk.NORMAL, text="▶  COMPILE")
        self._log(f"\n✘  ERROR: {msg}", tag="error")
        self._log(traceback_str, tag="error")
        self._set_status(f"✘  Error: {msg}", error=True)
        self._progress_var.set("")

    def _on_copy(self) -> None:
        if hasattr(self, "_last_shader_code") and self._last_shader_code:
            self.root.clipboard_clear()
            self.root.clipboard_append(self._last_shader_code)
            self._set_status("📋  GLSL code copied to clipboard!")
        else:
            messagebox.showwarning("Nothing to copy", "Compile a function first.")

    def _on_copy_c(self) -> None:
        if self._last_result:
            c_code = generate_c_reference(self._last_result)
            self.root.clipboard_clear()
            self.root.clipboard_append(c_code)
            self._set_status("🖥  C/C++ reference code copied to clipboard!")
        else:
            messagebox.showwarning("Nothing to copy", "Compile a function first.")

    def _on_save(self) -> None:
        if not hasattr(self, "_last_shader_code") or not self._last_shader_code:
            messagebox.showwarning("Nothing to save", "Compile a function first.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".glsl",
            filetypes=[("GLSL Shader", "*.glsl"), ("HLSL Shader", "*.hlsl"),
                       ("All Files", "*.*")],
            initialfile="approximate_curve.glsl",
            title="Save Shader Code",
        )
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self._last_shader_code)
            self._set_status(f"💾  Saved to {path}")

    def _on_reset(self) -> None:
        self._fn_var.set("1 / sqrt(x^2 - x + 1)")
        self._xmin_var.set("0.5")
        self._xmax_var.set("5.0")
        self._degree_var.set(4)
        self._degree_label.config(text="M = 4  (5 coefficients)")
        self._last_result = None
        self._copy_btn.config(state=tk.DISABLED)
        self._save_btn.config(state=tk.DISABLED)
        self._copy_c_btn.config(state=tk.DISABLED)
        self._log_clear()
        self._log_banner()
        self._set_status("Reset to defaults.")
        self._progress_var.set("")

    def _on_close(self) -> None:
        self.root.destroy()

    # ── Console helpers ───────────────────────────────────────────────────────

    def _log(self, text: str, tag: str = "") -> None:
        """Append a line to the output console (must be called on UI thread)."""
        self._console.config(state=tk.NORMAL)
        if tag:
            self._console.insert(tk.END, text + "\n", tag)
        else:
            self._console.insert(tk.END, text + "\n")
        self._console.config(state=tk.DISABLED)
        self._console.see(tk.END)

    def _thread_safe_log(self, text: str, tag: str = "") -> None:
        """Thread-safe wrapper: schedules _log on the UI thread via after()."""
        self.root.after(0, self._log, text, tag)

    def _log_clear(self) -> None:
        self._console.config(state=tk.NORMAL)
        self._console.delete("1.0", tk.END)
        self._console.config(state=tk.DISABLED)

    def _log_banner(self) -> None:
        """Print the welcome banner to the console."""
        lines = [
            ("═" * 66,            "header"),
            ("  Rationalize.FX — Curve-Mimic Compiler  v1.0", "header"),
            ("  Rational Interpolation via Chebyshev Nodes", "muted"),
            ("═" * 66,            "header"),
            ("",                   ""),
            ("  HOW IT WORKS:", "step"),
            ("  1.  Your expression is parsed into a safe callable f(x).", ""),
            ("  2.  M+1 Chebyshev nodes are placed in [Min X, Max X].", ""),
            ("  3.  A Vandermonde matrix in u=1/x is built and solved.", ""),
            ("  4.  Coefficients are formatted into unrolled shader code.", ""),
            ("",                   ""),
            ("  Enter a function above and press  ▶ COMPILE  to begin.", "muted"),
            ("",                   ""),
        ]
        for text, tag in lines:
            self._log(text, tag)

    # ── Status bar helpers ────────────────────────────────────────────────────

    def _set_status(self, msg: str, working=False, warning=False, error=False) -> None:
        self._status_var.set(msg)

    # ── Hover effects ─────────────────────────────────────────────────────────

    def _bind_hover(self, widget, hover_bg, hover_fg, normal_bg, normal_fg) -> None:
        widget.bind("<Enter>", lambda _: widget.config(bg=hover_bg, fg=hover_fg))
        widget.bind("<Leave>", lambda _: widget.config(bg=normal_bg, fg=normal_fg))
