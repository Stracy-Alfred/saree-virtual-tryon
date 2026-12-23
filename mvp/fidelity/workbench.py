"""Standalone Tk workbench. Blind review has its own window and never evaluates."""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from .annotation import _CHOICES, _FIELDS, _RATIOS
from .evaluator import Crop, RegionPair
from .reviews import read_review, save_review, validate_regions
from .workflow import (
    REGIONS, VISIBILITY, evaluate_pair, geometry_document, load_geometry, load_pair, local_path, write_json,
)


_PICTURES = [("JPEG or PNG", "*.jpg *.jpeg *.png")]
_JSON = [("JSON documents", "*.json")]
_SIDES = ("reference", "generated")
_CATEGORY_LABELS = {"border": "Border", "motif": "Motifs", "colour": "Main and contrast colours",
                    "texture": "Texture and embroidery", "pallu_pleat": "Pallu and pleats"}


class ImagePane(ttk.LabelFrame):
    def __init__(self, parent, title, select_box):
        super().__init__(parent, text=title, padding=6)
        self.select_box = select_box
        self.image = self.photo = self.box = self.start = None
        self.scale = (1, 1)
        self.canvas = tk.Canvas(self, background="#202629", highlightthickness=0, width=320, height=480)
        horizontal = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        vertical = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=horizontal.set, yscrollcommand=vertical.set)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        vertical.grid(row=1, column=1, sticky="ns")
        horizontal.grid(row=2, column=0, sticky="ew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        toolbar = ttk.Frame(self)
        toolbar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 4))
        ttk.Button(toolbar, text="Fit", command=self.draw).pack(side="left")
        ttk.Button(toolbar, text="100%", command=lambda: self.draw(original=True)).pack(side="left")
        self.dimensions = ttk.Label(toolbar, text="No image loaded")
        self.dimensions.pack(side="right")
        self.canvas.bind("<ButtonPress-1>", self._start_drag)
        self.canvas.bind("<B1-Motion>", self._preview_drag)
        self.canvas.bind("<ButtonRelease-1>", self._end_drag)

    def set_image(self, image):
        self.image = image
        self.box = None
        self.dimensions.configure(text=f"{image.width} × {image.height}")
        self.draw()

    def draw(self, *, original=False):
        if self.image is None:
            return
        self.canvas.update_idletasks()
        shown = self.image
        if not original:
            shown = self.image.copy()
            shown.thumbnail((max(320, self.canvas.winfo_width()), max(270, self.canvas.winfo_height())),
                            Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(shown, master=self.canvas)
        self.scale = (shown.width / self.image.width, shown.height / self.image.height)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, image=self.photo, anchor="nw")
        self.canvas.configure(scrollregion=(0, 0, shown.width, shown.height))
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)
        self.show_box(self.box)

    def show_box(self, box):
        self.box = box
        self.canvas.delete("region")
        if box:
            sx, sy = self.scale
            left, top, right, bottom = box
            self.canvas.create_rectangle(left * sx, top * sy, right * sx, bottom * sy,
                                         tags="region", outline="#ffd372", width=2)

    def _point(self, event):
        sx, sy = self.scale
        return (min(max(0, round(self.canvas.canvasx(event.x) / sx)), self.image.width),
                min(max(0, round(self.canvas.canvasy(event.y) / sy)), self.image.height))

    def _start_drag(self, event):
        if self.image is not None:
            self.start = self._point(event)

    def _preview_drag(self, event):
        if self.start is None:
            return None
        x, y = self._point(event)
        left, right = sorted((self.start[0], x))
        top, bottom = sorted((self.start[1], y))
        box = (left, top, right, bottom)
        self.show_box(box)
        return box

    def _end_drag(self, event):
        box = self._preview_drag(event)
        self.start = None
        if box and box[2] > box[0] and box[3] > box[1]:
            self.select_box(box)
        elif box:
            self.select_box(None)


class Workbench(ttk.Frame):
    def __init__(self, root, *, reviewer=None, review_file=None, review_archive=None, show_dataset=True):
        super().__init__(root, padding=12)
        self.root = root
        self.reviewer = reviewer
        self.review_file = local_path(review_file) if review_file is not None else None
        self.review_archive = local_path(review_archive) if review_archive is not None else None
        self.pair = None
        self.report = None
        self.report_geometry = ()
        self.labels = {}
        self.saved_review = None
        self.opinions = {}
        self.saved_archive_entry = None
        self.boxes = {}
        self.options = {}
        self.selected = "body"
        self.region = tk.StringVar(value=self.selected)
        self.status = tk.StringVar(value="Open a consented local JPEG or PNG pair.")
        self.pack(fill="both", expand=True)
        self.rowconfigure(1, weight=1)
        self.columnconfigure((0, 1), weight=1, uniform="image")
        header = ttk.Frame(self)
        header.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        if self.review_archive is None:
            ttk.Button(header, text="Open image pair", command=self.open_pair).pack(side="left")
        if self.reviewer is None and show_dataset:
            ttk.Button(header, text="Datasets", command=self.open_datasets).pack(side="left", padx=(6, 0))
        ttk.Label(header, textvariable=self.status, padding=(10, 0)).pack(side="left", fill="x", expand=True)
        self.panes = {}
        for index, (side, label) in enumerate(zip(_SIDES, ("Saree reference", "Generated try-on"))):
            pane = ImagePane(self, label, lambda box, side=side: self.set_box(side, box))
            pane.grid(row=1, column=index, sticky="nsew", padx=(0, 8))
            self.panes[side] = pane
        self.sidebar = ttk.Frame(self, padding=(5, 0))
        self.sidebar.grid(row=1, column=2, sticky="nsew")
        ttk.Label(self.sidebar, text="Physical region").pack(anchor="w")
        selector = ttk.Combobox(self.sidebar, textvariable=self.region, values=REGIONS, state="readonly")
        selector.pack(fill="x", pady=(2, 4))
        selector.bind("<<ComboboxSelected>>", self.select_region)
        ttk.Label(self.sidebar, text="Drag a rectangle in each image to mark the region.",
                  wraplength=330).pack(anchor="w", pady=(0, 4))
        if reviewer is None:
            self._build_evaluator()
        else:
            self._build_reviewer()

    def _actions(self, *entries):
        for name, command in entries:
            ttk.Button(self.sidebar, text=name, command=command).pack(fill="x", pady=2)

    def _build_evaluator(self):
        self.registered = tk.BooleanVar()
        self.calibrated = tk.BooleanVar()
        self.visibility = tk.StringVar(value="visible")
        self.turns = {side: tk.StringVar(value="0") for side in _SIDES}
        for side in _SIDES:
            row = ttk.Frame(self.sidebar)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=f"{side.title()} quarter turns CCW").pack(side="left")
            ttk.Combobox(row, values=(0, 1, 2, 3), textvariable=self.turns[side], width=3,
                         state="readonly").pack(side="right")
        ttk.Checkbutton(self.sidebar, text="Verified same physical region and scale",
                        variable=self.registered).pack(anchor="w")
        ttk.Checkbutton(self.sidebar, text="Verified comparable light and colour",
                        variable=self.calibrated).pack(anchor="w")
        ttk.Label(self.sidebar, text="Visibility across both images").pack(anchor="w")
        ttk.Combobox(self.sidebar, values=VISIBILITY, textvariable=self.visibility, state="readonly").pack(fill="x")
        self._actions(("Import geometry", self.import_geometry), ("Export geometry", self.export_geometry),
                      ("Run evaluation", self.run_evaluation), ("Export report", self.export_report),
                      ("Blind review handoff", self.export_handoff))
        result_frame = ttk.Frame(self.sidebar)
        result_frame.pack(fill="both", expand=True, pady=(6, 0))
        scrollbar = ttk.Scrollbar(result_frame)
        scrollbar.pack(side="right", fill="y")
        self.results = tk.Text(result_frame, height=14, width=45, wrap="word", state="disabled",
                               yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.results.yview)
        self.results.pack(fill="both", expand=True)

    def _build_reviewer(self):
        ttk.Label(self.sidebar, text=f"Blind review · reviewer {self.reviewer}").pack(anchor="w")
        self.facts_panel = ttk.Frame(self.sidebar)
        self.facts_panel.pack(fill="x", pady=4)
        self.confidence = tk.StringVar(value="low")
        ttk.Label(self.sidebar, text="Confidence").pack(anchor="w")
        ttk.Combobox(self.sidebar, values=("low", "medium", "high"), textvariable=self.confidence,
                     state="readonly").pack(fill="x")
        ttk.Label(self.sidebar, text="Explanation · avoid personal identifiers").pack(anchor="w")
        self.explanation = tk.Text(self.sidebar, height=3, width=45, wrap="word")
        self.explanation.pack(fill="x", pady=(0, 5))
        if self.review_archive is not None:
            self._actions(("Edit category labels", self.edit_opinions))
        self._actions(("Save / revise review", self.save_labels), ("Reopen saved review", self.reopen_labels),
                      ("Export saved labels", self.export_labels), ("Import region boxes", self.import_geometry),
                      ("Export region boxes", self.export_geometry))
        self._show_label_fields()

    def _guard(self, operation):
        try:
            return operation()
        except (OSError, ValueError) as exc:
            text = str(exc) if isinstance(exc, ValueError) else "The local file could not be read or written."
            messagebox.showerror("Fidelity workbench", text, parent=self.root)
            return None

    def open_pair(self):
        if self.pair is not None and (self.boxes or self.labels):
            if not messagebox.askyesno("Open another pair", "Discard unsaved workspace edits?", parent=self.root):
                return
        reference = filedialog.askopenfilename(parent=self.root, title="Choose the saree reference", filetypes=_PICTURES)
        if reference:
            generated = filedialog.askopenfilename(parent=self.root, title="Choose the generated result", filetypes=_PICTURES)
            if generated:
                self._guard(lambda: self.load(reference, generated))

    def open_datasets(self):
        from .dataset_workbench import DatasetWorkbench

        window = tk.Toplevel(self.root)
        DatasetWorkbench(window)

    def load(self, reference, generated, geometry=None):
        self.load_decoded(load_pair(reference, generated), geometry)

    def load_decoded(self, pair, geometry=None):
        review = self._read_review(pair) if self.reviewer is not None else None
        regions = load_geometry(geometry, pair.pair_id) if geometry is not None else ()
        self.pair, self.saved_review = pair, review
        self.labels = {row["region"]: row for row in review["regions"]} if review is not None else {}
        self.boxes.clear()
        self.options.clear()
        self.report = None
        for side in _SIDES:
            self.panes[side].set_image(getattr(pair, side))
        self._replace_geometry(regions)
        if self.reviewer is None:
            self._display("Draw paired textile regions and verify correspondence before evaluating.")
        else:
            self._show_label_fields()
        self.status.set(f"Pair {pair.pair_id[:12]} · " + (f"Review revision {review['revision']}" if review else "Review pending"))

    def _get_pair(self):
        if self.pair is None:
            raise ValueError("Open a reference and generated image pair first.")
        return self.pair

    def set_box(self, side, box):
        self.boxes[(self.selected, side)] = box
        if self.reviewer is None:
            self.registered.set(False)
            self.calibrated.set(False)
            self.report = None
            self._display("Region changed. Verify correspondence and run evaluation again.")
        else:
            self.options[self.selected] = (False, False, "visible", 0, 0)

    def select_region(self, _event=None):
        next_region = self.region.get()
        if next_region == self.selected:
            return
        if self.reviewer is None:
            self._remember_geometry()
        elif self._guard(self._remember_labels) is None:
            self.region.set(self.selected)
            return
        self.selected = next_region
        self._show_selected()

    def _show_selected(self):
        for side, pane in self.panes.items():
            pane.show_box(self.boxes.get((self.selected, side)))
        if self.reviewer is not None:
            self._show_label_fields()
            return
        registered, calibrated, visibility, reference_turns, generated_turns = self.options.get(
            self.selected, (False, False, "visible", 0, 0))
        self.registered.set(registered)
        self.calibrated.set(calibrated)
        self.visibility.set(visibility)
        self.turns["reference"].set(str(reference_turns))
        self.turns["generated"].set(str(generated_turns))

    def _remember_geometry(self):
        self.options[self.selected] = (self.registered.get(), self.calibrated.get(), self.visibility.get(),
                                       int(self.turns["reference"].get()), int(self.turns["generated"].get()))

    def _replace_geometry(self, pairs):
        self.boxes.clear()
        self.options.clear()
        for pair in pairs:
            for side in _SIDES:
                self.boxes[(pair.region, side)] = getattr(pair, side).box
            self.options[pair.region] = (pair.registered, pair.colour_calibrated, pair.visibility,
                                         pair.reference.quarter_turns, pair.generated.quarter_turns)
        if self.reviewer is None:
            self._show_selected()
        else:
            for side, pane in self.panes.items():
                pane.show_box(self.boxes.get((self.selected, side)))

    def _paired_geometry(self):
        if self.reviewer is None:
            self._remember_geometry()
        pairs = []
        for region in REGIONS:
            first, second = (self.boxes.get((region, side)) for side in _SIDES)
            if first and second:
                registered, calibrated, visibility, a, b = self.options.get(region, (False, False, "visible", 0, 0))
                pairs.append(RegionPair(region, Crop(first, a), Crop(second, b), registered, calibrated, visibility))
        return pairs

    def import_geometry(self):
        path = filedialog.askopenfilename(parent=self.root, filetypes=_JSON, title="Import paired geometry")
        if path and self._guard(lambda: self._import_geometry(path)):
            if self.reviewer is None:
                self._display("Geometry imported. Run evaluation to calculate a new report.")
            else:
                self.status.set("Region boxes imported for blind review.")

    def _import_geometry(self, path):
        self._replace_geometry(load_geometry(path, self._get_pair().pair_id))
        self.report = None
        return True

    def _write(self, name, document):
        path = filedialog.asksaveasfilename(parent=self.root, initialfile=name, defaultextension=".json", filetypes=_JSON)
        if path:
            write_json(path, document)
            self.status.set("JSON exported to your chosen local file.")

    def export_geometry(self):
        self._guard(lambda: self._write("geometry.json", geometry_document(self._get_pair().pair_id,
                                                                            self._paired_geometry())))

    def export_handoff(self):
        self._guard(lambda: self._write("review-handoff.json", {"version": 1, "pair_id": self._get_pair().pair_id,
                                                               "review_status": "pending"}))

    def export_report(self):
        if self.report is None or self.report_geometry != tuple(self._paired_geometry()):
            messagebox.showinfo("Fidelity workbench", "Run evaluation with the current region settings.", parent=self.root)
        else:
            self._guard(lambda: self._write("report.json", self.report))

    def run_evaluation(self):
        pairs = tuple(self._paired_geometry())
        result = self._guard(lambda: evaluate_pair(self._get_pair(), pairs))
        if result is not None:
            self.report = result
            self.report_geometry = pairs
            rows = [f"Assessment: {result['assessment'].upper()} · Human review {result['review_status']}"]
            for category in result["categories"]:
                score = "unscored" if category["score"] is None else f"{category['score']:.0f}/100"
                rows.append(f"{category['name']} · {category['assessment']} · {score} · {category['confidence']}")
            for finding in result["findings"]:
                rows.append(f"{finding['region']} · {finding['code']}\n{finding['reason']}")
            self._display("\n\n".join(rows))

    def _display(self, text):
        self.results.configure(state="normal")
        self.results.delete("1.0", "end")
        self.results.insert("1.0", text)
        self.results.configure(state="disabled")

    def _show_label_fields(self):
        for widget in self.facts_panel.winfo_children():
            widget.destroy()
        record = self.labels.get(self.selected, {})
        self.human_visibility = {}
        self.fields = {}
        for column, side in enumerate(_SIDES, 1):
            ttk.Label(self.facts_panel, text=side.title()).grid(row=0, column=column, sticky="w")
            observation = record.get(side, {"visibility": "unavailable", "facts": {}})
            visibility = tk.StringVar(value=observation["visibility"])
            self.human_visibility[side] = visibility
            ttk.Combobox(self.facts_panel, values=VISIBILITY, textvariable=visibility, width=12,
                         state="readonly").grid(row=1, column=column, sticky="ew", padx=2)
            for row, field in enumerate(_FIELDS[self.selected], 2):
                if column == 1:
                    ttk.Label(self.facts_panel, text=field.replace("_", " ")).grid(row=row, column=0, sticky="w")
                value = observation["facts"].get(field, "")
                if field == "motif_placement" and value != "":
                    value = ",".join(map(str, value))
                variable = tk.StringVar(value=value)
                self.fields[(side, field)] = variable
                if field in _CHOICES:
                    box = ttk.Combobox(self.facts_panel, textvariable=variable, width=12,
                                       values=("", *sorted(_CHOICES[field])), state="readonly")
                else:
                    box = ttk.Entry(self.facts_panel, textvariable=variable, width=14)
                box.grid(row=row, column=column, sticky="ew", padx=2, pady=1)
        ttk.Label(self.facts_panel, text="Width/span: 0–1. Placement: cell numbers 0–8 separated by commas.\n"
                                        "Artwork: design-1 … design-99, none or other.", wraplength=340).grid(
            row=10, column=0, columnspan=3, sticky="w", pady=(5, 0))
        self.confidence.set(record.get("confidence", "low"))
        self.explanation.delete("1.0", "end")
        self.explanation.insert("1.0", record.get("explanation", ""))

    def _remember_labels(self):
        row = {"region": self.selected, "confidence": self.confidence.get(),
               "explanation": self.explanation.get("1.0", "end-1c").strip()}
        for side in _SIDES:
            facts = {}
            for field in _FIELDS[self.selected]:
                value = self.fields[(side, field)].get().strip()
                if value:
                    if field in _RATIOS:
                        value = float(value)
                    elif field == "motif_placement":
                        value = sorted(int(cell.strip()) for cell in value.split(","))
                    facts[field] = value
            row[side] = {"visibility": self.human_visibility[side].get(), "facts": facts}
        self.labels[self.selected] = validate_regions([row])[0]
        return True

    def save_labels(self):
        def save():
            pair = self._get_pair()
            self._remember_labels()
            expected = self.saved_review["revision"] if self.saved_review else 0
            if self.review_archive is None:
                self.saved_review = save_review(self.review_file, pair.pair_id, self.reviewer,
                                                list(self.labels.values()), expected_revision=expected)
            else:
                from .dataset_reviews import save_dataset_review

                self.saved_archive_entry = save_dataset_review(self.review_archive, pair.pair_id, self.reviewer,
                                                               list(self.labels.values()), opinions=self.opinions,
                                                               expected_revision=expected)
                self.saved_review = self.saved_archive_entry["review"]
            self.status.set(f"Saved blind review revision {self.saved_review['revision']}.")
        self._guard(save)

    def reopen_labels(self):
        def reopen():
            review = self._read_review(self._get_pair())
            if review is None:
                raise ValueError("No review was saved for this pair and reviewer.")
            self.saved_review = review
            self.labels = {row["region"]: row for row in review["regions"]}
            self._show_label_fields()
            self.status.set(f"Reopened blind review revision {review['revision']}.")
        self._guard(reopen)

    def export_labels(self):
        if self.saved_review is None:
            messagebox.showinfo("Fidelity workbench", "Save a review before exporting its labels.", parent=self.root)
        elif self.review_archive is None:
            self._guard(lambda: self._write("review-labels.json", self.saved_review))
        else:
            from .dataset_reviews import export_review

            path = filedialog.asksaveasfilename(parent=self.root, initialfile="review-labels.json",
                                                defaultextension=".json", filetypes=_JSON)
            if path:
                self._guard(lambda: export_review(path, self.saved_archive_entry))

    def _read_review(self, pair):
        if self.review_archive is None:
            return read_review(self.review_file, pair.pair_id, self.reviewer)
        from .dataset_reviews import review_history

        history = review_history(self.review_archive, pair.pair_id, self.reviewer)
        self.saved_archive_entry = history[-1] if history else None
        self.opinions = self.saved_archive_entry["opinions"] if self.saved_archive_entry else {}
        return self.saved_archive_entry["review"] if self.saved_archive_entry else None

    def edit_opinions(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Blind category labels")
        dialog.transient(self.root)
        body = ttk.Frame(dialog, padding=12)
        body.pack(fill="both", expand=True)
        rows = {}
        ttk.Label(body, text="Compare the images in the reviewer window. Leave unsupported categories unassessable.",
                  wraplength=520).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 8))
        for row, (key, label) in enumerate(_CATEGORY_LABELS.items(), 1):
            saved = self.opinions.get(key, {})
            decision = tk.StringVar(value=saved.get("label", ""))
            confidence = tk.StringVar(value=saved.get("confidence", "low"))
            reason = tk.StringVar(value=saved.get("explanation", ""))
            rows[key] = (decision, confidence, reason)
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", padx=(0, 4), pady=2)
            ttk.Combobox(body, textvariable=decision, values=("", "same", "changed", "unassessable"), state="readonly",
                         width=14).grid(row=row, column=1, padx=2)
            ttk.Combobox(body, textvariable=confidence, values=("low", "medium", "high"), state="readonly",
                         width=8).grid(row=row, column=2, padx=2)
            ttk.Entry(body, textvariable=reason, width=33).grid(row=row, column=3, padx=2)

        def apply():
            self.opinions = {key: {"label": label.get(), "confidence": confidence.get(),
                                   "explanation": reason.get().strip()}
                             for key, (label, confidence, reason) in rows.items() if label.get()}
            self.status.set("Category labels ready. Save / revise review to preserve them.")
            dialog.destroy()

        ttk.Button(body, text="Apply labels", command=apply).grid(row=6, column=3, sticky="e", pady=(8, 0))


def launch(reference=None, generated=None, *, geometry=None, review_file=None, reviewer=None):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        raise ValueError("The workbench needs an interactive desktop. The JSON commands also run without a window.") from exc
    root.title("Saree Fidelity · Blind Review" if reviewer is not None else "Saree Fidelity · Local Workbench")
    root.geometry("1220x710")
    root.minsize(1000, 570)
    app = Workbench(root, reviewer=reviewer, review_file=review_file)
    if reference is not None and generated is not None:
        try:
            app.load(reference, generated, geometry)
        except (ValueError, OSError):
            root.destroy()
            raise
    root.mainloop()
