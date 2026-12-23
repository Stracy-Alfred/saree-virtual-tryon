"""Dataset manifest lifecycle tests using only fabricated local files."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from mvp.fidelity.dataset import add_entry, create_dataset, edit_entry, inspect_entry, load_entry, read_dataset, remove_entry


class DatasetManagementTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "dataset.json"
        create_dataset(self.path, "Synthetic manifest control", "synthetic")

    def picture(self, name, colour):
        path = self.root / name
        Image.new("RGB", (32, 32), colour).save(path)
        return path

    def test_missing_draft_becomes_ready_with_stable_entry_identity(self):
        reference = self.picture("reference.png", "navy")
        draft = add_entry(self.path, reference, None, provenance="verified")["entries"][0]
        self.assertEqual(inspect_entry(draft, "synthetic")["status"], "missing")
        self.assertIsNone(draft["pair_id"])
        generated = self.picture("generated.png", "gold")
        updated = edit_entry(self.path, draft["id"], generated=generated, provenance="verified")["entries"][0]
        self.assertEqual(draft["id"], updated["id"])
        self.assertEqual(inspect_entry(updated, "synthetic")["status"], "ready")
        self.assertEqual(load_entry(updated, "synthetic").pair_id, updated["pair_id"])

    def test_invalid_decode_is_visible_without_pretending_ready(self):
        reference = self.picture("reference.png", "navy")
        invalid = self.root / "invalid.png"
        invalid.write_bytes(b"synthetic invalid image")
        entry = add_entry(self.path, reference, invalid, provenance="verified")["entries"][0]
        self.assertEqual(inspect_entry(entry, "synthetic")["status"], "invalid")
        with self.assertRaises(ValueError):
            load_entry(entry, "synthetic")

    def test_remove_and_edit_preserve_originals_and_fail_stale_writes(self):
        reference = self.picture("reference.png", "navy")
        generated = self.picture("generated.png", "gold")
        original = (reference.read_bytes(), generated.read_bytes())
        manifest = add_entry(self.path, reference, generated, provenance="verified")
        entry = manifest["entries"][0]
        new = edit_entry(self.path, entry["id"], split="calibration", expected_revision=manifest["revision"])
        self.assertEqual(new["entries"][0]["pair_id"], entry["pair_id"])
        with self.assertRaisesRegex(ValueError, "changed"):
            remove_entry(self.path, entry["id"], expected_revision=manifest["revision"])
        self.assertEqual(remove_entry(self.path, entry["id"], expected_revision=new["revision"])["entries"], [])
        self.assertEqual((reference.read_bytes(), generated.read_bytes()), original)

    def test_corrupt_manifest_and_git_destination_are_rejected(self):
        self.path.write_bytes(b'{"version":1,"version":1}')
        with self.assertRaises(ValueError):
            read_dataset(self.path)
        checkout = self.root / "git-marker-fixture"
        (checkout / ".git").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "outside Git"):
            create_dataset(checkout / "private.json", "Synthetic guard", "synthetic")
