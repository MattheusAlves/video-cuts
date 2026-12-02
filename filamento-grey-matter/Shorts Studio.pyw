"""Windows interface for make_short.py."""
import os
import subprocess
import sys
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from make_short import STYLES, TRACKS

SCRIPT = Path(__file__).with_name("make_short.py").resolve()
VIDEOS = "*.avi *.mp4 *.mov *.mkv *.webm *.m4v"


class Studio:
    def __init__(self, root):
        self.root = root
        root.title("Filamento Grey Matter | Shorts Studio")
        root.minsize(660, 440)
        root.columnconfigure(0, weight=1)
        panel = ttk.Frame(root, padding=24)
        panel.grid(sticky="nsew")
        panel.columnconfigure(1, weight=1)
        ttk.Label(panel, text="Filamento Grey Matter", font=("Segoe UI", 19, "bold")).grid(
            row=0, columnspan=3, sticky="w")
        ttk.Label(panel, text="Shorts Studio   ·   1080 × 1920").grid(
            row=1, columnspan=3, sticky="w", pady=(0, 18))
        self.values = {}
        self.process = None
        self.last_output = None
        self.auto_output = ""
        fields = [
            ("source", "Timelapse", "", VIDEOS),
            ("hook", "Opening caption", "Can you guess the print?", None),
            ("name", "Reveal caption", "The finished print", None),
            ("reveal", "Reveal clip or photo¹", "", VIDEOS + " *.jpg *.jpeg *.png *.webp"),
            ("output", "Save MP4 as", "", "*.mp4"),
        ]
        for row, (key, label, default, patterns) in enumerate(fields, start=2):
            var = self.values[key] = tk.StringVar(value=default)
            ttk.Label(panel, text=label).grid(row=row, column=0, sticky="w", padx=(0, 14))
            ttk.Entry(panel, textvariable=var, width=45).grid(row=row, column=1, sticky="ew", pady=5)
            if patterns:
                ttk.Button(panel, text="Browse…", command=lambda k=key, p=patterns:
                           self.browse(k, p)).grid(row=row, column=2, padx=(8, 0))
        self.track = tk.StringVar(value=next(iter(TRACKS)))
        self.style = tk.StringVar(value=next(iter(STYLES)))
        self.custom_music = ""
        for row, label, var, choices in [
            (7, "Editing style", self.style, list(STYLES)),
            (8, "Soundtrack", self.track, list(TRACKS)),
        ]:
            ttk.Label(panel, text=label).grid(row=row, column=0, sticky="w")
            combo = ttk.Combobox(panel, textvariable=var, values=choices, state="readonly")
            combo.grid(row=row, column=1, sticky="ew", pady=5)
        self.track_combo = combo
        ttk.Button(panel, text="Import music…", command=self.import_music).grid(row=8, column=2, padx=(8, 0))
        ttk.Label(panel, text="¹ Leave blank to use the last frames.").grid(
            row=9, columnspan=2, sticky="w", pady=(4, 16))
        ttk.Button(panel, text="Listen", command=self.listen).grid(row=9, column=2)
        self.status = tk.StringVar(value="Choose a timelapse to begin.")
        ttk.Label(panel, textvariable=self.status).grid(row=10, columnspan=3, sticky="w")
        self.progress = ttk.Progressbar(panel, mode="indeterminate")
        self.progress.grid(row=11, columnspan=3, sticky="ew", pady=8)
        self.export = ttk.Button(panel, text="Export Short", command=self.render)
        self.export.grid(row=12, column=0, sticky="w")
        self.open_button = ttk.Button(panel, text="Play export", state="disabled",
                                      command=lambda: os.startfile(self.last_output))
        self.open_button.grid(row=12, column=1, sticky="w")
        root.protocol("WM_DELETE_WINDOW", self.close)

    def import_music(self):
        path = filedialog.askopenfilename(filetypes=[("Audio files", "*.mp3 *.m4a *.wav *.aac *.ogg *.flac"), ("All files", "*.*")])
        if path:
            self.custom_music = path
            label = "Imported · " + Path(path).name
            self.track_combo.configure(values=[*TRACKS, label])
            self.track.set(label)

    def listen(self):
        name = self.track.get()
        path = SCRIPT.parent / TRACKS[name] if name in TRACKS else self.custom_music
        try:
            os.startfile(path)
        except OSError as exc:
            messagebox.showerror("Cannot preview track", str(exc))

    def browse(self, key, patterns):
        if key == "output":
            value = filedialog.asksaveasfilename(defaultextension=".mp4",
                filetypes=[("MP4 video", "*.mp4")], confirmoverwrite=False)
        else:
            value = filedialog.askopenfilename(filetypes=[("Media files", patterns), ("All files", "*.*")])
        if value:
            self.values[key].set(value)
            if key == "source" and self.values["output"].get() in ("", self.auto_output):
                source = Path(value)
                self.auto_output = str(source.with_name(source.stem + "-short.mp4"))
                self.values["output"].set(self.auto_output)

    def render(self):
        if self.process:
            return
        values = {key: var.get().strip() for key, var in self.values.items()}
        output = Path(values["output"]).expanduser()
        if not Path(values["source"]).is_file():
            return messagebox.showerror("Choose a timelapse", "Select an existing video file.")
        if output.suffix.lower() != ".mp4" or output.exists() or not output.parent.is_dir():
            return messagebox.showerror("Choose an output", "Choose a new .mp4 filename in an existing folder.")
        args = [sys.executable, str(SCRIPT), values["source"], "--output", str(output),
                "--hook", values["hook"], "--name", values["name"]]
        args.extend(["--style", self.style.get()])
        if self.track.get() in TRACKS:
            args.extend(["--track", self.track.get()])
        else:
            args.extend(["--music", self.custom_music])
        if values["reveal"]:
            args.extend(["--reveal", values["reveal"]])
        self.log = tempfile.TemporaryFile()
        try:
            self.process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=self.log,
                stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError as exc:
            self.log.close()
            return messagebox.showerror("Could not start export", str(exc))
        self.pending_output = output.resolve()
        self.export.state(["disabled"])
        self.open_button.state(["disabled"])
        self.progress.start()
        self.status.set("Rendering " + output.name + "…")
        self.root.after(250, self.check)

    def check(self):
        code = self.process.poll()
        if code is None:
            self.root.after(250, self.check)
            return
        self.process = None
        self.progress.stop()
        self.export.state(["!disabled"])
        self.log.seek(0)
        details = self.log.read().decode(errors="replace")
        self.log.close()
        if code:
            self.status.set("Export failed.")
            messagebox.showerror("Export failed", details[:1800])
        else:
            self.last_output = self.pending_output
            self.status.set("Saved " + self.last_output.name)
            self.open_button.state(["!disabled"])

    def close(self):
        if self.process:
            messagebox.showinfo("Export in progress", "The export is running. Close this window when it finishes.")
        else:
            self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    Studio(window)
    window.mainloop()
