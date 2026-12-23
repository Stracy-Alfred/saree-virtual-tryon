"""Local dataset window for registration, blind review, metrics, and failure inspection."""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from .dataset import TAG_CHOICES, add_entry, create_dataset, edit_entry, inspect_entry, load_entry, read_dataset, remove_entry
from .dataset_analysis import analyze_failures
from .dataset_reviews import import_review
from .dataset_run import evaluation_steps, export_dataset_report, open_dataset_report, review_directory
from .workbench import Workbench
from .workflow import local_path


_JSON = [("JSON", "*.json")]
_IMAGES = [("JPEG or PNG", "*.jpg *.jpeg *.png")]


class DatasetWorkbench(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=12)
        self.root = root
        self.manifest_path = None
        self.manifest = None
        self.report = None
        self.gallery_rows = {}
        self.archive_view = False
        self.running = False
        self.split = tk.StringVar(value="holdout")
        self.status = tk.StringVar(value="Create or open a local dataset manifest.")
        root.title("Saree Fidelity · Dataset Validation")
        root.geometry("1060x670")
        root.minsize(800, 480)
        self.pack(fill="both", expand=True)
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 6))
        for label, action in (("New dataset", self.new_dataset), ("Open dataset", self.open_dataset),
                              ("Refresh manifest", self.refresh), ("Open report", self.open_report)):
            ttk.Button(bar, text=label, command=action).pack(side="left", padx=(0, 4))
        ttk.Label(self, textvariable=self.status, wraplength=980).pack(anchor="w", pady=(0, 6))
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True)
        self.pairs_tab = ttk.Frame(self.tabs, padding=6)
        self.metrics_tab = ttk.Frame(self.tabs, padding=6)
        self.gallery_tab = ttk.Frame(self.tabs, padding=6)
        for tab, name in ((self.pairs_tab, "Pairs"), (self.metrics_tab, "Metrics"), (self.gallery_tab, "Failure gallery")):
            self.tabs.add(tab, text=name)
        self._build_pairs()
        self._build_metrics()
        self._build_gallery()

    def _build_pairs(self):
        actions = ttk.Frame(self.pairs_tab)
        actions.pack(fill="x", pady=(0, 6))
        for label, action in (("Add pair", self.add_pair), ("Edit pair", self.edit_pair), ("Remove entry", self.remove_pair),
                              ("Check status", self.check_pair), ("View / map regions", self.view_pair),
                              ("Blind review", self.blind_review), ("Import labels", self.import_labels)):
            ttk.Button(actions, text=label, command=action).pack(side="left", padx=(0, 3))
        self.pairs = self._tree(self.pairs_tab, ("Reference", "Generated", "Split", "Consent", "Provenance", "State"),
                                (180, 180, 85, 85, 95, 100))

    def _build_metrics(self):
        actions = ttk.Frame(self.metrics_tab)
        actions.pack(fill="x", pady=(0, 6))
        ttk.Label(actions, text="Split").pack(side="left", padx=(0, 4))
        ttk.Combobox(actions, textvariable=self.split, values=("calibration", "holdout"), state="readonly",
                     width=13).pack(side="left", padx=(0, 8))
        ttk.Button(actions, text="Run evaluation", command=self.start_evaluation).pack(side="left", padx=(0, 4))
        ttk.Button(actions, text="Export report", command=self.export_report).pack(side="left")
        panel = ttk.Frame(self.metrics_tab)
        panel.pack(fill="both", expand=True)
        vertical = ttk.Scrollbar(panel)
        vertical.pack(side="right", fill="y")
        self.metrics = tk.Text(panel, wrap="word", state="disabled", yscrollcommand=vertical.set)
        vertical.configure(command=self.metrics.yview)
        self.metrics.pack(fill="both", expand=True)

    def _build_gallery(self):
        ttk.Button(self.gallery_tab, text="Inspect selected pair", command=self.inspect_gallery).pack(anchor="w", pady=(0, 6))
        self.gallery = self._tree(self.gallery_tab, ("Pair", "Category", "Machine", "Human / input", "Case"),
                                  (100, 110, 100, 155, 220))

    @staticmethod
    def _tree(parent, columns, widths):
        panel = ttk.Frame(parent)
        panel.pack(fill="both", expand=True)
        tree = ttk.Treeview(panel, columns=columns, show="headings", selectmode="browse")
        vertical = ttk.Scrollbar(panel, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(panel, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        panel.rowconfigure(0, weight=1)
        panel.columnconfigure(0, weight=1)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        for column, width in zip(columns, widths):
            tree.heading(column, text=column)
            tree.column(column, width=width, stretch=True)
        return tree

    def _guard(self, fn):
        try:
            return fn()
        except (OSError, ValueError) as exc:
            error = str(exc) if isinstance(exc, ValueError) else "A local file could not be accessed."
            messagebox.showerror("Fidelity dataset", error, parent=self.root)
            return None

    def _loaded(self):
        if self.manifest is None:
            raise ValueError("Create or open a dataset first.")
        return self.manifest

    def load(self, path):
        resolved = local_path(path)
        manifest = read_dataset(resolved)
        self.manifest_path = resolved
        self._show_manifest(manifest)

    def new_dataset(self):
        path = filedialog.asksaveasfilename(parent=self.root, title="Create private dataset outside the repository",
                                            defaultextension=".json", filetypes=_JSON)
        if not path:
            return
        name = simpledialog.askstring("Dataset name", "Short name without personal identifiers", parent=self.root)
        if not name:
            return
        real = messagebox.askyesnocancel("Dataset kind", "Create a real-image dataset? Choose No for fabricated fixtures.",
                                        parent=self.root)
        if real is not None and self._guard(lambda: create_dataset(path, name, "real" if real else "synthetic")):
            self._guard(lambda: self.load(path))

    def open_dataset(self):
        path = filedialog.askopenfilename(parent=self.root, title="Open dataset manifest", filetypes=_JSON)
        if path:
            self._guard(lambda: self.load(path))

    def refresh(self):
        if self.manifest_path is not None:
            self._guard(lambda: self.load(self.manifest_path))

    def _show_manifest(self, manifest):
        self.manifest = manifest
        self.report = None
        self.archive_view = False
        self._clear_report_views()
        self.pairs.delete(*self.pairs.get_children())
        for entry in manifest["entries"]:
            first, second = (Path(entry[key]).name if entry[key] else "Missing" for key in ("reference", "generated"))
            self.pairs.insert("", "end", iid=entry["id"], values=(first, second, entry["split"], entry["consent"],
                                                                  entry["provenance"], "Registered" if entry["pair_id"] else "Draft"))
        self.status.set(f"{manifest['name']} · {manifest['kind']} · revision {manifest['revision']} · {len(manifest['entries'])} pairs")

    def _clear_report_views(self):
        self._set_metrics("Run an evaluation for one split or open a saved report.")
        self.gallery.delete(*self.gallery.get_children())
        self.gallery_rows.clear()

    def _selected(self):
        if self.running:
            raise ValueError("Wait for the current dataset evaluation before editing or opening pairs.")
        selected = self.pairs.selection()
        if not selected:
            raise ValueError("Select an image pair first.")
        for entry in self._loaded()["entries"]:
            if entry["id"] == selected[0]:
                return entry
        raise ValueError("The selected entry is no longer in the manifest.")

    def save_entry(self, fields, *, entry=None):
        revision = self._loaded()["revision"]
        if entry is None:
            values = dict(fields)
            reference, generated = (values.pop(name) for name in ("reference", "generated"))
            updated = add_entry(self.manifest_path, reference, generated, expected_revision=revision, **values)
        else:
            updated = edit_entry(self.manifest_path, entry["id"], expected_revision=revision, **fields)
        self._show_manifest(updated)
        return updated

    def add_pair(self):
        if self._guard(self._loaded):
            PairDialog(self, None)

    def edit_pair(self):
        entry = self._guard(self._selected)
        if entry:
            PairDialog(self, entry)

    def remove_pair(self):
        entry = self._guard(self._selected)
        if entry and messagebox.askyesno("Remove entry", "Remove this manifest entry? Original files and reviews are retained.", parent=self.root):
            manifest = self._guard(lambda: remove_entry(self.manifest_path, entry["id"],
                                                        expected_revision=self._loaded()["revision"]))
            if manifest:
                self._show_manifest(manifest)

    def check_pair(self):
        def check():
            entry = self._selected()
            status = inspect_entry(entry, self._loaded()["kind"])
            self.pairs.set(entry["id"], "State", status["status"])
            self.status.set(status["reason"])
        self._guard(check)

    def _decode_entry(self, entry):
        return load_entry(entry, self._loaded()["kind"])

    def view_pair(self):
        self._guard(lambda: self._open_pair(self._selected()))

    def _open_pair(self, entry, *, reviewer=None):
        pair = self._decode_entry(entry)
        window = tk.Toplevel(self.root)
        window.title("Saree Fidelity · Blind Dataset Review" if reviewer is not None else "Saree Fidelity · Dataset Pair")
        window.geometry("1220x710")
        try:
            archive = review_directory(self.manifest_path) if reviewer is not None else None
            workbench = Workbench(window, reviewer=reviewer, review_archive=archive, show_dataset=False)
            workbench.load_decoded(pair)
            if entry.get("geometry"):
                try:
                    workbench._import_geometry(entry["geometry"])
                except (OSError, ValueError):
                    workbench.status.set("Saved region geometry is unavailable or invalid. Images are open without it.")
        except (OSError, ValueError):
            window.destroy()
            raise
        if reviewer is not None:
            # Hide other windows in this Tk session before a reviewer can see an assessment.
            primary = self.root._root()
            hidden = [item for item in _windows(primary) if item != window and item.state() == "normal"]
            for item in hidden:
                item.withdraw()
            starting = workbench.saved_review["revision"] if workbench.saved_review else None

            def close():
                revision = workbench.saved_review["revision"] if workbench.saved_review else None
                window.destroy()
                for item in hidden:
                    if item.winfo_exists():
                        item.deiconify()
                if revision != starting:
                    self.report = None
                    self._clear_report_views()
                    self.status.set("Blind review saved. Run evaluation again to compare the latest labels.")
            window.protocol("WM_DELETE_WINDOW", close)
        return workbench

    def blind_review(self):
        entry = self._guard(self._selected)
        if entry:
            reviewer = simpledialog.askinteger("Blind review", "Pseudonymous reviewer number", minvalue=1, maxvalue=999,
                                                parent=self.root)
            if reviewer is not None:
                self._guard(lambda: self._open_pair(entry, reviewer=reviewer))

    def import_labels(self):
        entry = self._guard(self._selected)
        if not entry:
            return
        path = filedialog.askopenfilename(parent=self.root, filetypes=_JSON, title="Import structured blind labels")
        if path:
            def import_for_pair():
                pair = self._decode_entry(entry)
                import_review(review_directory(self.manifest_path), local_path(path), pair_id=pair.pair_id)
                self.report = None
                self._clear_report_views()
                self.status.set("Review imported. Run evaluation again to include the latest labels.")
            self._guard(import_for_pair)

    def start_evaluation(self):
        if self.running or self._guard(self._loaded) is None:
            return
        path, split, revision = self.manifest_path, self.split.get(), self.manifest["revision"]
        steps = evaluation_steps(path, split, expected_revision=revision)
        self.running = True
        self.status.set(f"Evaluating {split} locally…")

        def advance():
            try:
                completed, report = next(steps)
            except (OSError, ValueError) as exc:
                self.running = False
                self.status.set(str(exc) if isinstance(exc, ValueError) else "A local input could not be read.")
                return
            if report is None:
                self.status.set(f"Evaluating {split} locally · {completed} pairs checked")
                self.root.after(1, advance)
                return
            self.running = False
            if path != self.manifest_path or revision != self.manifest["revision"]:
                self.status.set("The open manifest changed during evaluation. Run again to see current results.")
            else:
                self._guard(lambda: self.show_report(report))

        self.root.after(1, advance)

    def show_report(self, report, *, archived=False):
        metrics_text = format_report(report)
        analysis = analyze_failures(report)
        self.report = report
        self.archive_view = archived
        self._set_metrics(metrics_text + "\n\n" + self._group_summary(analysis))
        self._show_gallery(analysis)
        label = "Saved report" if archived else "Evaluated"
        self.status.set(f"{label} · {report['kind']} · {report['split']} · {report['pair_count']} pairs · revision {report['manifest_revision']}")
        self.tabs.select(self.metrics_tab)

    @staticmethod
    def _group_summary(analysis):
        lines = ["Failure subgroups"]
        for group in analysis["groups"]:
            error = group["error_rate"]
            verdict = "insufficient evidence" if error["value"] is None else f"{error['value']:.1%} errors"
            rank = f" · rank {group['rank']}" if group["rank"] is not None else ""
            lines.append(f"{group['dimension']}: {group['value']} · {group['category']} · "
                         f"{error['numerator']}/{error['denominator']} firm errors · {group['pair_count']} pairs · {verdict}{rank}")
        return "\n".join(lines)

    def _set_metrics(self, value):
        self.metrics.configure(state="normal")
        self.metrics.delete("1.0", "end")
        self.metrics.insert("1.0", value)
        self.metrics.configure(state="disabled")

    def _show_gallery(self, analysis):
        self.gallery.delete(*self.gallery.get_children())
        self.gallery_rows.clear()
        for row in analysis["gallery"]:
            reasons = row["reasons"]
            human = next((reason for reason in reasons if reason in ("unlabelled", "disagreement", "review_invalid")), "")
            iid = self.gallery.insert("", "end", values=(row["pair_id"][:12], row["category"], row["decision"],
                                                         human, ", ".join(reasons)))
            self.gallery_rows[iid] = row

    def inspect_gallery(self):
        try:
            selected = self.gallery.selection()
            if not selected:
                raise ValueError("Select a gallery case first.")
            case = self.gallery_rows[selected[0]]
            for entry in self._loaded()["entries"]:
                if entry["id"] == case["entry_id"] and entry["pair_id"] == case["pair_id"]:
                    board = self._open_pair(entry)
                    evidence = [f"{f['region']} · {f['code']}" for f in case["findings"]]
                    board._display("Stored case evidence\n\n" + "\n".join(evidence or ["No scoped textile findings were available."]))
                    return
            raise ValueError("Open the matching dataset and image pair to inspect this case.")
        except (OSError, ValueError) as exc:
            messagebox.showerror("Fidelity dataset", str(exc) if isinstance(exc, ValueError) else "A local pair could not be accessed.", parent=self.root)

    def export_report(self):
        if self.report is None:
            messagebox.showinfo("Fidelity dataset", "Run an evaluation or open a report first.", parent=self.root)
            return
        path = filedialog.asksaveasfilename(parent=self.root, initialfile="dataset-report.json", defaultextension=".json", filetypes=_JSON)
        if path:
            def write():
                export_dataset_report(path, self.report)
                self.status.set("Dataset report exported without source paths or reviewer identities.")
            self._guard(write)

    def open_report(self):
        path = filedialog.askopenfilename(parent=self.root, title="Open exported dataset report", filetypes=_JSON)
        if path:
            self._guard(lambda: self.show_report(open_dataset_report(path), archived=True))


def format_report(report):
    state = [f"{report['dataset_name']} · {report['kind']} · {report['split']} · {report['pair_count']} pairs"]
    for name, category in report["categories"].items():
        state.append(f"\n{name.replace('_', ' ').title()}")
        confusion = category["confusion"]
        state.append(" · ".join(f"{key.upper()} {confusion[key]}" for key in ("tp", "fp", "fn", "tn"))
                     + f" · {confusion['total']} firm comparisons")
        for label, metric in category["metrics"].items():
            count = f"{metric['numerator']}/{metric['denominator']}"
            value = (f"{metric['value']:.1%}" if metric["value"] is not None else metric["reason"])
            state.append(f"{label.replace('_', ' ')} · {count} · {value}")
    return "\n".join(state)


def _windows(widget):
    if isinstance(widget, (tk.Tk, tk.Toplevel)):
        yield widget
    for child in widget.winfo_children():
        yield from _windows(child)


class PairDialog:
    def __init__(self, parent, entry):
        self.parent, self.entry = parent, entry
        window = tk.Toplevel(parent.root)
        self.window = window
        window.title("Edit local pair" if entry else "Register local pair")
        window.transient(parent.root)
        panel = ttk.Frame(window, padding=12)
        panel.pack(fill="both", expand=True)
        panel.columnconfigure(1, weight=1)
        self.fields = {}
        for row, (key, label, filetypes) in enumerate((("reference", "Reference image", _IMAGES),
                                                       ("generated", "Generated image", _IMAGES),
                                                       ("geometry", "Optional region geometry", _JSON))):
            value = tk.StringVar(value=(entry or {}).get(key) or "")
            self.fields[key] = value
            ttk.Label(panel, text=label).grid(row=row, column=0, sticky="w", pady=2)
            ttk.Entry(panel, textvariable=value, width=52).grid(row=row, column=1, sticky="ew", padx=4)
            ttk.Button(panel, text="Browse", command=lambda v=value, f=filetypes: self.browse(v, f)).grid(row=row, column=2)
        choices = {"split": ("holdout", "calibration"), "consent": ("pending", "approved", "withdrawn"),
                   "provenance": ("pending", "verified", "unverified"), **TAG_CHOICES}
        for row, (key, options) in enumerate(choices.items(), 3):
            existing = (entry or {}).get(key) or (entry or {}).get("tags", {}).get(key)
            value = tk.StringVar(value=existing or options[0])
            self.fields[key] = value
            ttk.Label(panel, text=key.replace("_", " ").title()).grid(row=row, column=0, sticky="w", pady=2)
            ttk.Combobox(panel, values=options, state="readonly", textvariable=value).grid(row=row, column=1, sticky="ew", padx=4)
        ttk.Label(panel, text="Record only consent and provenance you have verified. Original images remain in place.",
                  wraplength=520).grid(row=12, column=0, columnspan=3, sticky="w", pady=8)
        ttk.Button(panel, text="Save entry", command=self.save).grid(row=13, column=2, sticky="e")
        for role in ("reference", "generated"):
            self.fields[role].trace_add("write", self._source_changed)

    def _source_changed(self, *_event):
        # A replacement needs fresh attestations and a new physical region map.
        self.fields["consent"].set("pending")
        self.fields["provenance"].set("pending")
        self.fields["geometry"].set("")

    def browse(self, value, filetypes):
        path = filedialog.askopenfilename(parent=self.window, filetypes=filetypes)
        if path:
            value.set(path)

    def save(self):
        fields = {name: value.get().strip() for name, value in self.fields.items()}
        fields["tags"] = {name: fields.pop(name) for name in TAG_CHOICES}
        for path in ("reference", "generated", "geometry"):
            fields[path] = fields[path] or None
        if self.parent._guard(lambda: self.parent.save_entry(fields, entry=self.entry)):
            self.window.destroy()


def launch_dataset(manifest=None):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise ValueError("The dataset workbench needs an interactive desktop.") from exc
    app = DatasetWorkbench(root)
    try:
        if manifest is not None:
            app.load(manifest)
    except (OSError, ValueError):
        root.destroy()
        raise
    root.mainloop()
