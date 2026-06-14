"""Tkinter GUI for MarkItDown.

A deliberately small, single-window app: add files, pick where the Markdown
should go, press Convert. Conversion runs on a background thread and reports
progress back to the UI through a thread-safe queue.
"""

from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List, Optional

from .converter import SUPPORTED_EXTENSIONS, ConversionResult, MarkItDownConverter
from .version import APP_NAME, get_version

# Optional native drag-and-drop. Falls back to the "Add files" button if absent.
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD

    _DND_AVAILABLE = True
except Exception:  # pragma: no cover - optional dependency
    TkinterDnD = None  # type: ignore
    DND_FILES = None  # type: ignore
    _DND_AVAILABLE = False


MERGED_FILENAME = "MarkItDown-output.md"


def _make_root():
    """Create the root window. Returns ``(root, dnd_active)``.

    Drag-and-drop (tkinterdnd2) is used only when its native ``tkdnd`` library
    loads cleanly. In a frozen build the bundled Tcl/Tk can reject it ("incompatible
    stubs mechanism"); in that case we silently fall back to a plain Tk window and
    rely on the file picker, rather than crashing.
    """
    if _DND_AVAILABLE:
        try:
            return TkinterDnD.Tk(), True
        except Exception:
            # The half-initialised root may have registered itself as the Tk
            # default root — drop it before creating a clean one.
            if getattr(tk, "_default_root", None) is not None:
                try:
                    tk._default_root.destroy()
                except Exception:
                    pass
                tk._default_root = None
    return tk.Tk(), False


def _parse_dnd_files(data: str) -> List[str]:
    """Parse the path list handed over by tkdnd on a drop event.

    Multiple paths are space-separated; any path containing spaces is wrapped
    in {curly braces}.
    """
    items: List[str] = []
    token = ""
    in_brace = False
    for ch in data:
        if ch == "{":
            in_brace, token = True, ""
        elif ch == "}":
            in_brace = False
            items.append(token)
            token = ""
        elif ch == " " and not in_brace:
            if token:
                items.append(token)
            token = ""
        else:
            token += ch
    if token:
        items.append(token)
    return [i for i in items if i]


class MarkItDownApp:
    def __init__(self, root: tk.Tk, dnd_active: bool = False) -> None:
        self.root = root
        self.dnd_active = dnd_active
        self.converter = MarkItDownConverter()

        self.files: List[str] = []                       # queued source paths
        self.results: Dict[str, ConversionResult] = {}   # path -> result
        self._msg_queue: "queue.Queue[tuple]" = queue.Queue()
        self._worker: Optional[threading.Thread] = None

        # Tk variables for the options.
        self.output_mode = tk.StringVar(value="beside")  # "beside" | "custom"
        self.output_dir = tk.StringVar(value="")
        self.merge_var = tk.BooleanVar(value=False)
        self.keep_images_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Pronto.")

        self._build_ui()
        self.root.after(100, self._poll_queue)

    # ----------------------------------------------------------------- UI ---
    def _build_ui(self) -> None:
        self.root.title(f"{APP_NAME} — da documenti a Markdown")
        self.root.minsize(900, 560)
        self.root.geometry("1040x640")

        style = ttk.Style(self.root)
        # 'clam' is available everywhere and looks consistent across platforms;
        # on macOS the native 'aqua' theme is kept for a more familiar look.
        if "aqua" not in style.theme_names():
            try:
                style.theme_use("clam")
            except tk.TclError:
                pass
        style.configure("Title.TLabel", font=("Helvetica", 20, "bold"))
        style.configure("Subtitle.TLabel", foreground="#666666")
        style.configure("Convert.TButton", font=("Helvetica", 13, "bold"), padding=8)

        self._build_menu()

        # Header -------------------------------------------------------------
        header = ttk.Frame(self.root, padding=(16, 14, 16, 6))
        header.pack(fill="x")
        ttk.Label(header, text=APP_NAME, style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Converti PDF, Word, Excel, PowerPoint, immagini e altro in Markdown.",
            style="Subtitle.TLabel",
        ).pack(anchor="w")

        # Body: two resizable panes -----------------------------------------
        panes = ttk.PanedWindow(self.root, orient="horizontal")
        panes.pack(fill="both", expand=True, padx=16, pady=(6, 8))

        left = ttk.Frame(panes)
        right = ttk.Frame(panes)
        panes.add(left, weight=1)
        panes.add(right, weight=1)

        self._build_queue(left)
        self._build_options(left)
        self._build_actions(left)
        self._build_preview(right)

        # Status bar ---------------------------------------------------------
        status = ttk.Frame(self.root, relief="groove")
        status.pack(fill="x", side="bottom")
        ttk.Label(status, textvariable=self.status_var, anchor="w", padding=(10, 4)).pack(
            fill="x"
        )

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)

        filemenu = tk.Menu(menubar, tearoff=0)
        filemenu.add_command(label="Aggiungi file…", command=self._add_files, accelerator="Cmd/Ctrl+O")
        filemenu.add_separator()
        filemenu.add_command(label="Esci", command=self.root.destroy)
        menubar.add_cascade(label="File", menu=filemenu)

        helpmenu = tk.Menu(menubar, tearoff=0)
        helpmenu.add_command(label="Informazioni", command=self._show_about)
        menubar.add_cascade(label="Aiuto", menu=helpmenu)

        self.root.config(menu=menubar)
        self.root.bind("<Control-o>", lambda _e: self._add_files())
        self.root.bind("<Command-o>", lambda _e: self._add_files())

    def _build_queue(self, parent: ttk.Frame) -> None:
        box = ttk.LabelFrame(parent, text="File da convertire", padding=8)
        box.pack(fill="both", expand=True)

        tree_wrap = ttk.Frame(box)
        tree_wrap.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(
            tree_wrap, columns=("stato",), selectmode="extended", height=8
        )
        self.tree.heading("#0", text="File")
        self.tree.heading("stato", text="Stato")
        self.tree.column("#0", width=300, anchor="w")
        self.tree.column("stato", width=90, anchor="center", stretch=False)

        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        # Drag-and-drop target (only when tkdnd actually loaded).
        if self.dnd_active:
            self.tree.drop_target_register(DND_FILES)
            self.tree.dnd_bind("<<Drop>>", self._on_drop)

        hint = (
            "Trascina qui i file oppure usa «Aggiungi file…»"
            if self.dnd_active
            else "Usa «Aggiungi file…» per scegliere i documenti"
        )
        ttk.Label(box, text=hint, style="Subtitle.TLabel").pack(anchor="w", pady=(6, 4))

        btns = ttk.Frame(box)
        btns.pack(fill="x")
        ttk.Button(btns, text="Aggiungi file…", command=self._add_files).pack(side="left")
        ttk.Button(btns, text="Rimuovi", command=self._remove_selected).pack(side="left", padx=6)
        ttk.Button(btns, text="Svuota", command=self._clear_files).pack(side="left")

    def _build_options(self, parent: ttk.Frame) -> None:
        box = ttk.LabelFrame(parent, text="Opzioni", padding=8)
        box.pack(fill="x", pady=(8, 0))

        ttk.Radiobutton(
            box,
            text="Salva accanto al file originale",
            variable=self.output_mode,
            value="beside",
            command=self._sync_output_state,
        ).grid(row=0, column=0, columnspan=3, sticky="w")

        ttk.Radiobutton(
            box,
            text="Salva in una cartella:",
            variable=self.output_mode,
            value="custom",
            command=self._sync_output_state,
        ).grid(row=1, column=0, sticky="w")

        self.output_entry = ttk.Entry(box, textvariable=self.output_dir)
        self.output_entry.grid(row=1, column=1, sticky="ew", padx=6)
        self.output_browse = ttk.Button(box, text="Sfoglia…", command=self._choose_output_dir)
        self.output_browse.grid(row=1, column=2)
        box.columnconfigure(1, weight=1)

        ttk.Checkbutton(
            box,
            text="Unisci tutto in un unico file Markdown",
            variable=self.merge_var,
        ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))

        ttk.Checkbutton(
            box,
            text="Mantieni le immagini incorporate (data URI, file più grande)",
            variable=self.keep_images_var,
        ).grid(row=3, column=0, columnspan=3, sticky="w")

        self._sync_output_state()

    def _build_actions(self, parent: ttk.Frame) -> None:
        box = ttk.Frame(parent, padding=(0, 10, 0, 0))
        box.pack(fill="x")

        self.convert_btn = ttk.Button(
            box, text="Converti", style="Convert.TButton", command=self._start_conversion
        )
        self.convert_btn.pack(fill="x")

        self.progress = ttk.Progressbar(box, mode="determinate")
        self.progress.pack(fill="x", pady=(8, 0))

    def _build_preview(self, parent: ttk.Frame) -> None:
        box = ttk.LabelFrame(parent, text="Anteprima Markdown", padding=8)
        box.pack(fill="both", expand=True)

        text_wrap = ttk.Frame(box)
        text_wrap.pack(fill="both", expand=True)

        self.preview = tk.Text(
            text_wrap,
            wrap="word",
            undo=True,
            font=("Menlo", 12) if os.name != "nt" else ("Consolas", 11),
            padx=8,
            pady=8,
        )
        pvsb = ttk.Scrollbar(text_wrap, orient="vertical", command=self.preview.yview)
        self.preview.configure(yscrollcommand=pvsb.set)
        self.preview.pack(side="left", fill="both", expand=True)
        pvsb.pack(side="right", fill="y")
        self.preview.insert("1.0", "L'anteprima del Markdown convertito apparirà qui.")
        self.preview.configure(state="disabled")

        btns = ttk.Frame(box)
        btns.pack(fill="x", pady=(8, 0))
        ttk.Button(btns, text="Copia", command=self._copy_preview).pack(side="left")
        ttk.Button(btns, text="Salva con nome…", command=self._save_preview_as).pack(
            side="left", padx=6
        )

    # ------------------------------------------------------------ actions ---
    def _add_files(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in SUPPORTED_EXTENSIONS)
        paths = filedialog.askopenfilenames(
            title="Scegli i file da convertire",
            filetypes=[("Documenti supportati", patterns), ("Tutti i file", "*.*")],
        )
        self._add_paths(list(paths))

    def _add_paths(self, paths: List[str]) -> None:
        added = 0
        for path in paths:
            path = os.path.abspath(path)
            if not os.path.isfile(path) or path in self.files:
                continue
            self.files.append(path)
            self.tree.insert("", "end", iid=path, text=os.path.basename(path), values=("",))
            added += 1
        if added:
            self.status_var.set(f"{len(self.files)} file in coda.")

    def _remove_selected(self) -> None:
        for iid in self.tree.selection():
            if iid in self.files:
                self.files.remove(iid)
            self.results.pop(iid, None)
            self.tree.delete(iid)
        self.status_var.set(f"{len(self.files)} file in coda.")

    def _clear_files(self) -> None:
        self.files.clear()
        self.results.clear()
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self._set_preview("L'anteprima del Markdown convertito apparirà qui.")
        self.status_var.set("Pronto.")

    def _on_drop(self, event) -> None:  # pragma: no cover - requires GUI/dnd
        self._add_paths(_parse_dnd_files(event.data))

    def _on_tree_select(self, _event=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        result = self.results.get(sel[0])
        if result is None:
            return
        self._set_preview(result.markdown if result.ok else f"⚠️ {result.error}")

    def _sync_output_state(self) -> None:
        custom = self.output_mode.get() == "custom"
        state = "normal" if custom else "disabled"
        self.output_entry.configure(state=state)
        self.output_browse.configure(state=state)

    def _choose_output_dir(self) -> None:
        path = filedialog.askdirectory(title="Scegli la cartella di destinazione")
        if path:
            self.output_dir.set(path)

    # --------------------------------------------------------- conversion ---
    def _start_conversion(self) -> None:
        if self._worker and self._worker.is_alive():
            return
        if not self.files:
            messagebox.showinfo(APP_NAME, "Aggiungi almeno un file da convertire.")
            return

        if self.output_mode.get() == "custom":
            out_dir = self.output_dir.get().strip()
            if not out_dir:
                messagebox.showwarning(APP_NAME, "Scegli una cartella di destinazione.")
                return
            try:
                os.makedirs(out_dir, exist_ok=True)
            except OSError as exc:
                messagebox.showerror(APP_NAME, f"Cartella non valida:\n{exc}")
                return

        self.results.clear()
        for iid in self.tree.get_children():
            self.tree.set(iid, "stato", "…")

        self.convert_btn.configure(state="disabled", text="Conversione in corso…")
        self.progress.configure(value=0, maximum=len(self.files))
        self.status_var.set("Avvio conversione…")

        files = list(self.files)
        options = dict(
            keep_data_uris=self.keep_images_var.get(),
            merge=self.merge_var.get(),
            mode=self.output_mode.get(),
            out_dir=self.output_dir.get().strip(),
        )
        self._worker = threading.Thread(
            target=self._run_conversion, args=(files, options), daemon=True
        )
        self._worker.start()

    def _run_conversion(self, files: List[str], options: dict) -> None:
        """Runs on a background thread. Communicates only via the message queue."""
        merged_parts: List[str] = []
        ok_count = 0
        for index, path in enumerate(files, start=1):
            self._msg_queue.put(("progress", index, len(files), os.path.basename(path)))
            result = self.converter.convert_file(
                path, keep_data_uris=options["keep_data_uris"]
            )
            if result.ok:
                ok_count += 1
                if options["merge"]:
                    heading = result.title or os.path.basename(path)
                    merged_parts.append(f"# {heading}\n\n{result.markdown}\n")
                else:
                    self._write_single(result, options)
            self._msg_queue.put(("result", result))

        merged_path = None
        if options["merge"] and merged_parts:
            merged_path = self._write_merged(merged_parts, files, options)

        self._msg_queue.put(
            ("done", {"ok": ok_count, "total": len(files), "merged_path": merged_path})
        )

    def _target_dir(self, source: str, options: dict) -> str:
        if options["mode"] == "custom" and options["out_dir"]:
            return options["out_dir"]
        return os.path.dirname(source)

    def _write_single(self, result: ConversionResult, options: dict) -> None:
        out_dir = self._target_dir(result.source, options)
        base = os.path.splitext(os.path.basename(result.source))[0]
        out_path = os.path.join(out_dir, base + ".md")
        try:
            with open(out_path, "w", encoding="utf-8") as fh:
                fh.write(result.markdown)
            result.output_path = out_path
        except OSError as exc:
            result.error = f"Conversione riuscita ma salvataggio fallito: {exc}"

    def _write_merged(
        self, parts: List[str], files: List[str], options: dict
    ) -> Optional[str]:
        out_dir = (
            options["out_dir"]
            if options["mode"] == "custom" and options["out_dir"]
            else os.path.dirname(files[0])
        )
        out_path = os.path.join(out_dir, MERGED_FILENAME)
        try:
            with open(out_path, "w", encoding="utf-8") as fh:
                fh.write("\n\n---\n\n".join(parts))
            return out_path
        except OSError as exc:
            self._msg_queue.put(("error", f"Salvataggio del file unito fallito: {exc}"))
            return None

    # ------------------------------------------------------ queue polling ---
    def _poll_queue(self) -> None:
        try:
            while True:
                msg = self._msg_queue.get_nowait()
                self._handle_message(msg)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_queue)

    def _handle_message(self, msg: tuple) -> None:
        kind = msg[0]
        if kind == "progress":
            _, index, total, name = msg
            self.status_var.set(f"Converto {index}/{total}: {name}")
        elif kind == "result":
            result: ConversionResult = msg[1]
            self.results[result.source] = result
            if self.tree.exists(result.source):
                self.tree.set(result.source, "stato", "✓" if result.ok else "✗")
            # Set the value directly: ttk's step() wraps back to 0 at the maximum.
            self.progress.configure(value=len(self.results))
            self._set_preview(result.markdown if result.ok else f"⚠️ {result.error}")
        elif kind == "error":
            messagebox.showerror(APP_NAME, msg[1])
        elif kind == "done":
            self._on_conversion_done(msg[1])

    def _on_conversion_done(self, summary: dict) -> None:
        self.convert_btn.configure(state="normal", text="Converti")
        ok, total = summary["ok"], summary["total"]
        failed = total - ok
        parts = [f"{ok} convertiti"]
        if failed:
            parts.append(f"{failed} con errori")
        if summary.get("merged_path"):
            parts.append(f"file unito: {os.path.basename(summary['merged_path'])}")
        self.status_var.set("Completato — " + ", ".join(parts) + ".")
        if failed:
            messagebox.showwarning(
                APP_NAME,
                f"{ok} file convertiti, {failed} con errori.\n"
                "Seleziona un file con ✗ per vederne il dettaglio.",
            )

    # ----------------------------------------------------------- preview ---
    def _set_preview(self, text: str) -> None:
        self.preview.configure(state="normal")
        self.preview.delete("1.0", "end")
        self.preview.insert("1.0", text)

    def _copy_preview(self) -> None:
        text = self.preview.get("1.0", "end-1c")
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.status_var.set("Markdown copiato negli appunti.")

    def _save_preview_as(self) -> None:
        text = self.preview.get("1.0", "end-1c")
        if not text.strip():
            return
        path = filedialog.asksaveasfilename(
            title="Salva Markdown",
            defaultextension=".md",
            filetypes=[("Markdown", "*.md"), ("Tutti i file", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
            self.status_var.set(f"Salvato: {path}")
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"Salvataggio fallito:\n{exc}")

    def _show_about(self) -> None:
        messagebox.showinfo(
            f"Informazioni su {APP_NAME}",
            f"{APP_NAME} GUI\n"
            f"Basato sulla libreria MarkItDown v{get_version()}.\n\n"
            "Converte documenti in Markdown, in locale e gratuitamente.",
        )


def run() -> int:
    """Create the window and run the Tk event loop. Returns a process exit code."""
    root, dnd_active = _make_root()
    MarkItDownApp(root, dnd_active=dnd_active)
    root.mainloop()
    return 0
