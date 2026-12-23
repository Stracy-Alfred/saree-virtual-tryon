"""Run the optional fidelity workbench or its local file commands."""

import argparse
import json
import sys

from .workflow import (
    REGIONS, Crop, RegionPair, evaluate_pair, geometry_document, load_geometry, load_pair,
    local_path, read_json, review_status, write_json,
)


def _pair_args(parser):
    parser.add_argument("reference", help="Local saree reference JPEG or PNG")
    parser.add_argument("generated", help="Local generated try-on JPEG or PNG")


def _review_args(parser, *, required=True):
    parser.add_argument("--reviewer", type=int, required=required, help="Pseudonymous number from 1 to 999")
    parser.add_argument("--review-file", required=required, help="Local JSON file for one reviewer and image pair")


def _demo(directory):
    from tests.fidelity import fixtures

    directory = local_path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    reference = directory / "reference.png"
    generated = directory / "generated.png"
    geometry = directory / "geometry.json"
    report = directory / "report.json"
    if any(path.exists() for path in (reference, generated, geometry, report)):
        raise ValueError("The demo output names already exist. Choose a fresh directory.")
    source = fixtures.canvas(edge_b=fixtures.bordered(16), body=fixtures.patterned(fixtures.SPARSE),
                             pallu=fixtures.pallu_design())
    changed = fixtures.canvas(edge_a=fixtures.bordered(16), edge_b=fixtures.bordered(16),
                              body=fixtures.patterned(fixtures.SPARSE), pallu=fixtures.pallu_design())
    for path, image in ((reference, source), (generated, changed)):
        with path.open("xb") as stream:
            image.save(stream, format="PNG")
    pair = load_pair(reference, generated)
    pairs = [RegionPair(region, Crop(fixtures.BOXES[region]), Crop(fixtures.BOXES[region]), True, True)
             for region in REGIONS]
    write_json(geometry, geometry_document(pair.pair_id, pairs))
    result = evaluate_pair(pair, pairs)
    write_json(report, result)
    return {"dataset": "synthetic", "reference": str(reference), "generated": str(generated),
            "geometry": str(geometry), "report": str(report), "assessment": result["assessment"],
            "findings": [finding["code"] for finding in result["findings"]]}


def _dataset_demo(directory):
    from .dataset import _manifest_path, add_entry, create_dataset
    from tests.fidelity import fixtures

    directory = local_path(directory)
    manifest_path = _manifest_path(directory / "dataset.json")
    directory.mkdir(parents=True, exist_ok=True)
    cases = (("matched", "holdout"), ("extra-border", "holdout"), ("unmapped", "holdout"),
             ("calibration", "calibration"))
    targets = [directory / f"{name}-{side}.{extension}" for name, _split in cases
               for side, extension in (("reference", "png"), ("generated", "png"), ("geometry", "json"))]
    if manifest_path.exists() or any(path.exists() for path in targets):
        raise ValueError("Choose a fresh directory for the synthetic dataset demo.")
    create_dataset(manifest_path, "Synthetic software checks", "synthetic")
    for index, (name, split) in enumerate(cases, 1):
        reference = directory / f"{name}-reference.png"
        generated = directory / f"{name}-generated.png"
        first = fixtures.canvas(edge_b=fixtures.bordered(16), body=fixtures.patterned(fixtures.SPARSE))
        last = fixtures.canvas(edge_b=fixtures.bordered(16), body=fixtures.patterned(fixtures.SPARSE))
        if name == "extra-border":
            last.paste(fixtures.bordered(16), fixtures.BOXES["edge_a"][:2])
        for number, (path, image) in enumerate(((reference, first), (generated, last))):
            image.putpixel((image.width - 1, image.height - 1), (index * 12 + number, 1, 1))
            with path.open("xb") as stream:
                image.save(stream, format="PNG")
        geometry = None
        if name != "unmapped":
            pair = load_pair(reference, generated)
            geometry = directory / f"{name}-geometry.json"
            crops = [RegionPair(region, Crop(fixtures.BOXES[region]), Crop(fixtures.BOXES[region]), True, True)
                     for region in REGIONS]
            write_json(geometry, geometry_document(pair.pair_id, crops))
        add_entry(manifest_path, reference, generated, geometry=geometry, split=split, consent="approved",
                  provenance="verified", tags={"border_style": "single", "motif_complexity": "simple",
                                               "lighting": "even", "alignment": "registered" if geometry else "ambiguous"})
    return {"manifest": str(manifest_path), "kind": "synthetic", "holdout_pairs": 3,
            "calibration_pairs": 1, "human_reviews": 0}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = parser.add_subparsers(dest="task", required=True)
    gui = tasks.add_parser("gui", help="Open the local image-pair evaluator")
    gui.add_argument("reference", nargs="?")
    gui.add_argument("generated", nargs="?")
    gui.add_argument("--geometry")
    review = tasks.add_parser("review", help="Open a private, blind reviewer window")
    _pair_args(review)
    _review_args(review)
    review.add_argument("--geometry", help="Optional geometry document with no predictions or reviewer labels")
    score = tasks.add_parser("evaluate", help="Compare a pair and return a JSON report")
    _pair_args(score)
    _review_args(score, required=False)
    score.add_argument("--geometry", help="Geometry and visibility JSON, separate from human labels")
    score.add_argument("--output", help="New JSON file for the report")
    save = tasks.add_parser("save-review", help="Validate and save local reviewer labels from JSON")
    _pair_args(save)
    _review_args(save)
    save.add_argument("--labels", required=True, help="JSON list of human region observations")
    save.add_argument("--expected-revision", type=int, required=True, help="Use 0 before the first save")
    export = tasks.add_parser("export-review", help="Read or export one validated blind review")
    _pair_args(export)
    _review_args(export)
    export.add_argument("--output", help="New JSON file for the exported labels")
    demo = tasks.add_parser("demo", help="Write synthetic input images, geometry and an actual evaluator report")
    demo.add_argument("--directory", required=True)
    dataset = tasks.add_parser("dataset", help="Open the local multi-pair dataset workbench")
    dataset.add_argument("--manifest")
    dataset_demo = tasks.add_parser("dataset-demo", help="Create a four-pair synthetic dataset without reviewer labels")
    dataset_demo.add_argument("--directory", required=True)
    dataset_evaluate = tasks.add_parser("dataset-evaluate", help="Evaluate and compare one dataset split")
    dataset_evaluate.add_argument("manifest")
    dataset_evaluate.add_argument("--split", choices=("calibration", "holdout"), default="holdout")
    dataset_evaluate.add_argument("--output", help="New report JSON outside Git")
    args = parser.parse_args(argv)
    try:
        if args.task == "demo":
            result = _demo(args.directory)
        elif args.task == "dataset-demo":
            result = _dataset_demo(args.directory)
        elif args.task == "dataset-evaluate":
            from .dataset_run import evaluate_dataset, export_dataset_report

            result = evaluate_dataset(args.manifest, args.split)
            if args.output:
                export_dataset_report(args.output, result)
        elif args.task == "dataset":
            from .dataset_workbench import launch_dataset

            launch_dataset(args.manifest)
            return 0
        elif args.task in ("gui", "review"):
            from .workbench import launch

            if bool(args.reference) != bool(args.generated):
                raise ValueError("Supply both image paths or open both from the workbench.")
            launch(args.reference, args.generated, geometry=getattr(args, "geometry", None),
                   review_file=getattr(args, "review_file", None), reviewer=getattr(args, "reviewer", None))
            return 0
        else:
            from .reviews import read_review, save_review

            pair = load_pair(args.reference, args.generated)
            if bool(args.review_file) != (args.reviewer is not None):
                raise ValueError("Supply both --review-file and --reviewer to check review status.")
            review_file = local_path(args.review_file) if args.review_file else None
            if args.task == "evaluate":
                pairs = load_geometry(args.geometry, pair.pair_id) if args.geometry else ()
                result = evaluate_pair(pair, pairs)
                if review_file is not None:
                    result["review_status"] = review_status(read_review(review_file, pair.pair_id, args.reviewer))
            elif args.task == "save-review":
                saved = save_review(review_file, pair.pair_id, args.reviewer, read_json(args.labels),
                                    expected_revision=args.expected_revision)
                result = {"pair_id": pair.pair_id, "revision": saved["revision"], "review_status": review_status(saved)}
            else:
                result = read_review(review_file, pair.pair_id, args.reviewer)
                if result is None:
                    raise ValueError("There is no saved review for this pair and reviewer.")
            if getattr(args, "output", None):
                write_json(args.output, result)
                if args.task == "export-review":
                    result = {"pair_id": pair.pair_id, "revision": result["revision"], "exported": True}
        print(json.dumps(result, indent=2, ensure_ascii=True, allow_nan=False))
    except (OSError, ValueError) as exc:
        # File-system exceptions can contain identifying local paths.
        message = "A local file could not be opened or saved. Check its location and permissions." if isinstance(exc, OSError) else str(exc)
        print(f"Fidelity workbench: {message}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
