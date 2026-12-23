"""Open a private, local visual comparison of genuine try-on artifacts."""

import argparse
from dataclasses import dataclass
from math import isfinite
import sys

from PIL.Image import Image

from .workflow import decode_image


_TIMINGS = {"provider": "Provider-reported generation", "browser": "Browser end-to-end"}
_ORIGINS = {"genlook": "Genlook run (operator supplied)", "unverified": "Operator supplied · provenance unverified"}
_CHECKLIST = ("Body colour · Border position and asymmetry · Motif placement and size · Pallu · Pleats · "
              "Texture and embroidery · Identity and proportions")


@dataclass(frozen=True)
class Artifact:
    image: Image
    digest: bytes
    caption: str


@dataclass(frozen=True)
class Comparison:
    reference: Artifact
    baseline: Artifact | None
    candidate: Artifact | None
    same_inputs: bool

    @property
    def evidence_note(self):
        if self.baseline is None or self.candidate is None:
            return "Both genuine outputs are needed for a before/after verdict."
        if self.candidate.digest == self.baseline.digest:
            return "Both output files match byte-for-byte."
        if self.candidate.digest == self.reference.digest:
            return "The candidate matches the original textile file byte-for-byte."
        if self.baseline.digest == self.reference.digest:
            return "The baseline matches the original textile file byte-for-byte."
        if not self.same_inputs:
            return "Same inputs are unconfirmed. Treat the comparison as exploratory."
        return "The operator confirmed the same source photos. Assess visible differences in the outputs."


def _result(path, origin, seconds, timing):
    if path is None:
        if origin is not None or seconds is not None or timing is not None:
            raise ValueError("Supply the result image before entering its provenance or timing.")
        return None
    if origin is not None and origin not in _ORIGINS:
        raise ValueError("Select a supported result provenance.")
    caption = _ORIGINS[origin or "unverified"]
    if seconds is None and timing is None:
        caption += "\nNo measured duration supplied."
    else:
        if type(seconds) not in (int, float) or not isfinite(seconds) or seconds <= 0 or timing not in _TIMINGS:
            raise ValueError("Supply a positive elapsed time and its measurement scope together.")
        caption += f"\n{_TIMINGS[timing]}: {seconds:g} s"
    digest, image = decode_image(path)
    return Artifact(image, digest, caption)


def prepare_comparison(reference, *, baseline=None, candidate=None, baseline_origin=None,
                       candidate_origin=None, baseline_seconds=None, candidate_seconds=None,
                       baseline_timing=None, candidate_timing=None, same_inputs=False):
    if same_inputs and (baseline is None or candidate is None):
        raise ValueError("Supply both actual result images to attest to the same source photos.")
    digest, image = decode_image(reference)
    return Comparison(Artifact(image, digest, "Original saree photograph"),
                      _result(baseline, baseline_origin, baseline_seconds, baseline_timing),
                      _result(candidate, candidate_origin, candidate_seconds, candidate_timing), same_inputs)


def build_window(root, comparison):
    """Mount the views and keep timings/provenance with their respective artifacts."""
    from tkinter import ttk

    from .workbench import ImagePane

    root.title("Saree try-on comparison · local")
    root.geometry("1320x720")
    root.minsize(850, 500)
    view = ttk.Frame(root, padding=12)
    view.pack(fill="both", expand=True)
    view.rowconfigure(2, weight=1)
    ttk.Label(view, text="Saree try-on comparison", font=("TkDefaultFont", 16, "bold")).grid(
        row=0, column=0, columnspan=3, sticky="w")
    ttk.Label(view, text=comparison.evidence_note, wraplength=800).grid(
        row=1, column=0, columnspan=3, sticky="w", pady=(4, 9))

    columns = (
        ("Original saree", comparison.reference, ""),
        ("Baseline output", comparison.baseline, "No baseline image supplied."),
        ("Candidate output", comparison.candidate, "Candidate result pending. No image supplied."),
    )
    panes = []
    for column, (title, artifact, status) in enumerate(columns):
        view.columnconfigure(column, weight=1, uniform="comparison")
        if artifact is None:
            pending = ttk.LabelFrame(view, text=title, padding=10)
            pending.grid(row=2, column=column, sticky="nsew", padx=4)
            ttk.Label(pending, text=status, wraplength=220).pack(anchor="nw")
            panes.append(None)
            continue
        pane = ImagePane(view, title, lambda _box: None)
        pane.grid(row=2, column=column, sticky="nsew", padx=4)
        for event in ("<ButtonPress-1>", "<B1-Motion>", "<ButtonRelease-1>"):
            pane.canvas.unbind(event)
        ttk.Label(view, text=artifact.caption, wraplength=260).grid(
            row=3, column=column, sticky="nw", padx=4, pady=(4, 0))
        panes.append(pane)

    ttk.Label(view, text=_CHECKLIST, wraplength=800).grid(
        row=4, column=0, columnspan=3, sticky="w", pady=(10, 0))
    view.update_idletasks()
    for pane, (_, artifact, _) in zip(panes, columns):
        if pane is not None:
            pane.set_image(artifact.image)
    return panes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True, help="Original saree JPEG or PNG")
    for result in ("baseline", "candidate"):
        parser.add_argument(f"--{result}", help="Actual result JPEG or PNG")
        parser.add_argument(f"--{result}-origin", choices=_ORIGINS)
        parser.add_argument(f"--{result}-seconds", type=float)
        parser.add_argument(f"--{result}-timing", choices=_TIMINGS)
    parser.add_argument("--same-inputs", action="store_true", help="Operator confirms both runs used the same source photos")
    args = parser.parse_args(argv)
    try:
        comparison = prepare_comparison(**vars(args))
    except (OSError, ValueError) as exc:
        error = "A local image could not be opened." if isinstance(exc, OSError) else str(exc)
        print(f"Saree comparison: {error}", file=sys.stderr)
        return 2

    import tkinter as tk

    try:
        root = tk.Tk()
    except tk.TclError:
        print("Saree comparison requires an interactive desktop.", file=sys.stderr)
        return 2
    build_window(root, comparison)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
