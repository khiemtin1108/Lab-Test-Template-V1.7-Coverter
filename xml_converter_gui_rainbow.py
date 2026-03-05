# -*- coding: utf-8 -*-
"""
xml_converter_gui_v4.py — Professional GUI with Progress Bar + Color Theme
"""

import os
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import pandas as pd

# Ensure core module can be imported
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from xml_converter_core_v2 import convert_excel_to_xml
from shared_functions import set_test_type


class ExcelXMLConverterGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Excel → XML Converter")
        self.root.geometry("750x330")
        self.root.minsize(680, 280)

        # Modern theme
        style = ttk.Style()
        style.theme_use("clam")

        # Custom colors
        ACCENT = "#3A7FF6"
        HEADER_BG = "#004180"
        HEADER_FG = "#ff0000"

        # Style for accent button
        style.configure("Accent.TButton",
                        foreground="white",
                        background=ACCENT,
                        borderwidth=0,
                        focusthickness=3,
                        focuscolor=ACCENT)

        style.map("Accent.TButton",
                  background=[("active", "#1E66D0")])

        # Style progress bar color
        style.configure("Color.Horizontal.TProgressbar",
                        troughcolor="#E0E0E0",
                        background=ACCENT,
                        thickness=10)

        self.excel_var = tk.StringVar()
        self.outdir_var = tk.StringVar()
        self.sheet_var = tk.StringVar()

        self.build_ui(HEADER_BG, HEADER_FG)

    # ----------------------------------------------------------------------
    def build_ui(self, header_bg, header_fg):

        # ============================================================
        # 🔥 HEADER ĐÃ ĐƯỢC CHỈNH SỬA (CĂN GIỮA)
        # ============================================================
        header = tk.Frame(self.root, bg=header_bg, height=48)
        header.pack(fill="x")

        tk.Label(
            header,
            text="LTT 1.7 Converter Tool",
            fg=header_fg,
            bg=header_bg,
            font=("Segoe UI", 18, "bold")
        ).pack(pady=8)   # Căn giữa hoàn toàn
        # ============================================================

        frm = ttk.Frame(self.root, padding=14)
        frm.pack(fill="both", expand=True)

        # Excel input
        ttk.Label(frm, text="Excel file:").grid(row=0, column=0, sticky="w")
        ttk.Entry(frm, textvariable=self.excel_var, width=60).grid(
            row=0, column=1, sticky="we", padx=(6, 6)
        )
        ttk.Button(frm, text="Browse…", command=self.pick_excel).grid(row=0, column=2)

        # Sheet selection
        ttk.Label(frm, text="Sheet (optional):").grid(row=1, column=0, sticky="w")
        self.sheet_combo = ttk.Combobox(frm, textvariable=self.sheet_var, width=40)
        self.sheet_combo.grid(row=1, column=1, sticky="w", padx=(6, 6))

        # Output folder
        ttk.Label(frm, text="Output folder:").grid(row=2, column=0, sticky="w")
        ttk.Entry(frm, textvariable=self.outdir_var, width=60).grid(
            row=2, column=1, sticky="we", padx=(6, 6)
        )
        ttk.Button(frm, text="Browse…", command=self.pick_outdir).grid(row=2, column=2)

        # Generate button (accent style)
        self.generate_btn = ttk.Button(frm,
                                       text="Generate XML",
                                       style="Accent.TButton",
                                       command=self.generate)
        self.generate_btn.grid(row=4, column=1, pady=12)

        # Progress bar (hidden initially)
        self.progress = ttk.Progressbar(frm,
                                        mode="indeterminate",
                                        style="Color.Horizontal.TProgressbar")
        self.progress.grid(row=5, column=1, sticky="we", pady=(10, 0))
        self.progress.grid_remove()

        # Status bar
        self.status = ttk.Label(self.root, text="Ready", anchor="w")
        self.status.pack(fill="x", side="bottom")

        #Test Type
        ttk.Label(frm, text="Test Type:").grid(row=3, column=0, sticky="w")

        self.test_type_var = tk.StringVar()
        self.test_type_combo = ttk.Combobox(
            frm,
            textvariable=self.test_type_var,
            values=["Software Test", "System Test"],
            state="readonly",
            width=40
        )
        self.test_type_combo.grid(row=3, column=1, sticky="w", padx=6)
        self.test_type_combo.current(0)


        frm.columnconfigure(1, weight=1)

    # ----------------------------------------------------------------------
    # File pickers
    def pick_excel(self):
        path = filedialog.askopenfilename(
            title="Select Excel file",
            filetypes=[("Excel files", "*.xlsx")]
        )
        if not path:
            return

        self.excel_var.set(path)
        self.load_sheet_names(path)

    def load_sheet_names(self, excel_path):
        try:
            sheets = pd.ExcelFile(excel_path).sheet_names
            self.sheet_combo["values"] = sheets
        except Exception as e:
            messagebox.showerror("Error", f"Cannot read sheet names:\n{e}")

    def pick_outdir(self):
        path = filedialog.askdirectory()
        if path:
            self.outdir_var.set(path)

    # ----------------------------------------------------------------------
    # Conversion logic
    def generate(self):
        excel = self.excel_var.get().strip()
        outdir = self.outdir_var.get().strip()
        sheet = self.sheet_var.get().strip() or None

        if not excel or not os.path.exists(excel):
            messagebox.showerror("Error", "Please select a valid Excel file.")
            return

        if not outdir or not os.path.isdir(outdir):
            messagebox.showerror("Error", "Please select a valid output folder.")
            return

        # Đồng bộ test_type sang shared_functions trước khi convert
        set_test_type(self.test_type_var.get())

        self.status.config(text="Generating XML files…")
        self.generate_btn.config(state="disabled")

        # Show and start progress bar
        self.progress.grid()
        self.progress.start(12)

        # Run on background thread
        threading.Thread(
            target=self.worker_convert,
            args=(excel, outdir, sheet),
            daemon=True
        ).start()

    def worker_convert(self, excel, outdir, sheet):
        try:
            outputs = convert_excel_to_xml(excel, outdir, sheet)
            self.finish_success(outputs)
        except Exception as e:
            self.finish_error(str(e))

    # ----------------------------------------------------------------------
    # Thread‑safe UI updates
    def finish_success(self, outputs):
        self.root.after(0, lambda: [
            self.progress.stop(),
            self.progress.grid_remove(),
            self.generate_btn.config(state="normal"),
            self.status.config(text="Done"),
            messagebox.showinfo("Done", f"Generated {len(outputs)} XML file(s).")
        ])

    def finish_error(self, msg):
        self.root.after(0, lambda: [
            self.progress.stop(),
            self.progress.grid_remove(),
            self.generate_btn.config(state="normal"),
            self.status.config(text="Error"),
            messagebox.showerror("Error", msg)
        ])


def run_gui():
    root = tk.Tk()
    ExcelXMLConverterGUI(root)
    root.mainloop()


if __name__ == "__main__":
    run_gui()