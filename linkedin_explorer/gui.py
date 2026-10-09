"""A small window around the same code as the command line (tkinter, standard library)."""
from __future__ import annotations

import os
import queue
import threading

from . import cli


def main() -> int:
    try:
        import tkinter as tk
        from tkinter import filedialog, ttk
    except ImportError:
        print("tkinter is not available in this Python. Use the command line instead:")
        print("  python3 -m linkedin_explorer EXPORT --out FOLDER")
        return 1

    root = tk.Tk()
    root.title("LinkedIn Explorer")
    root.geometry("640x460")
    root.columnconfigure(1, weight=1)
    root.rowconfigure(5, weight=1)

    cfg = cli.load_config()
    export_var = tk.StringVar(value=(cli.latest_export(cfg["inbox"]) or "") if cfg.get("inbox") else "")
    out_var = tk.StringVar(value=cfg.get("out") or os.path.join(os.path.expanduser("~"), "linkedin-output"))
    what_var = tk.StringVar(value="all")
    dry_var = tk.BooleanVar(value=False)
    messages = queue.Queue()

    def pick_folder(var):
        d = filedialog.askdirectory(title="Choose a folder")
        if d:
            var.set(d)

    def pick_zip():
        f = filedialog.askopenfilename(title="Choose the export .zip",
                                       filetypes=[("Zip files", "*.zip"), ("All files", "*")])
        if f:
            export_var.set(f)

    pad = {"padx": 8, "pady": 4}
    ttk.Label(root, text="Export (folder or zip)").grid(row=0, column=0, sticky="w", **pad)
    ttk.Entry(root, textvariable=export_var).grid(row=0, column=1, sticky="ew", **pad)
    bar = ttk.Frame(root)
    bar.grid(row=0, column=2, **pad)
    ttk.Button(bar, text="Folder…", command=lambda: pick_folder(export_var)).pack(side="left")
    ttk.Button(bar, text="Zip…", command=pick_zip).pack(side="left", padx=(4, 0))

    ttk.Label(root, text="Target folder").grid(row=1, column=0, sticky="w", **pad)
    ttk.Entry(root, textvariable=out_var).grid(row=1, column=1, sticky="ew", **pad)
    ttk.Button(root, text="Choose…", command=lambda: pick_folder(out_var)).grid(row=1, column=2, **pad)

    ttk.Label(root, text="Make").grid(row=2, column=0, sticky="w", **pad)
    ttk.Combobox(root, textvariable=what_var, state="readonly", width=14,
                 values=["all", "connections", "posts"]).grid(row=2, column=1, sticky="w", **pad)
    ttk.Checkbutton(root, text="Dry run (write nothing)", variable=dry_var).grid(row=3, column=1, sticky="w", **pad)

    run_btn = ttk.Button(root, text="Run")
    run_btn.grid(row=4, column=1, sticky="w", **pad)

    log = tk.Text(root, height=12, wrap="word", state="disabled")
    log.grid(row=5, column=0, columnspan=3, sticky="nsew", padx=8, pady=(4, 8))

    def append(line):
        log.configure(state="normal")
        log.insert("end", line + "\n")
        log.see("end")
        log.configure(state="disabled")

    def pump():
        try:
            while True:
                append(messages.get_nowait())
        except queue.Empty:
            pass
        root.after(100, pump)

    def work(export_path, out_dir, what, dry):
        try:
            code = cli.run(export_path, out_dir, what, dry, log=messages.put)
            if code != 0:
                messages.put("Finished with errors.")
        except Exception as e:  # keep the window alive and say what happened
            messages.put("ERROR: %s" % e)
        finally:
            root.after(0, lambda: run_btn.configure(state="normal"))

    def start():
        if not export_var.get().strip() or not out_var.get().strip():
            append("Choose an export and a target folder first.")
            return
        run_btn.configure(state="disabled")
        threading.Thread(target=work, daemon=True,
                         args=(export_var.get(), out_var.get(), what_var.get(), dry_var.get())).start()

    run_btn.configure(command=start)
    pump()
    root.mainloop()
    return 0
