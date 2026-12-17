"""H04/H10: task-owned synthetic records and bounded lineage deletion."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from experiments.harness.runtime import WorkspaceError, SyntheticWorkspace


class WorkspaceTests(unittest.TestCase):
    def test_write_once_hash_mutation_and_parent_lineage_cleanup(self):
        with SyntheticWorkspace(max_bytes=128) as workspace:
            root_id = "ROOT01"
            digest = workspace.write(root_id, b"synthetic parent")
            child_digest = workspace.write("CHILD01", b"synthetic child", parents=(root_id,))
            self.assertTrue(workspace.verify(root_id, digest))
            self.assertEqual(workspace.peak_bytes, len(b"synthetic parent") + len(b"synthetic child"))
            removed = workspace.delete_lineage(root_id)
            self.assertEqual(set(removed), {root_id, "CHILD01"})
            self.assertEqual(workspace.current_bytes, 0)
            self.assertFalse(workspace.verify(root_id, digest))

    def test_disk_byte_mutation_fails_workspace_hash_verification(self):
        with SyntheticWorkspace(max_bytes=64) as workspace:
            digest = workspace.write("SOURCE01", b"fabricated")
            (workspace.root / "SOURCE01").write_bytes(b"mutated")
            with self.assertRaises(WorkspaceError):
                workspace.verify("SOURCE01", digest)

    def test_duplicate_id_empty_payload_and_unknown_parent_rejected(self):
        with SyntheticWorkspace(max_bytes=64) as workspace:
            workspace.write("SOURCE01", b"one")
            with self.assertRaises(WorkspaceError):
                workspace.write("SOURCE01", b"two")
            with self.assertRaises(WorkspaceError):
                workspace.write("CHILD01", b"x", parents=("MISSING",))
            with self.assertRaises(WorkspaceError):
                workspace.write("EMPTY01", b"")

    def test_byte_cap_rejects_before_write_and_tracks_peak(self):
        with SyntheticWorkspace(max_bytes=4) as workspace:
            workspace.write("SOURCE01", b"1234")
            with self.assertRaises(WorkspaceError):
                workspace.write("CHILD01", b"5", parents=("SOURCE01",))
            self.assertEqual(workspace.current_bytes, 4)
            self.assertEqual(workspace.peak_bytes, 4)

    def test_malformed_identifier_and_link_are_rejected_without_touching_external_file(self):
        with tempfile.TemporaryDirectory() as external:
            sentinel = Path(external) / "keep.txt"
            sentinel.write_bytes(b"keep")
            with SyntheticWorkspace(max_bytes=64) as workspace:
                for bad_id in ("../keep", str(sentinel), "CON", "x/../y"):
                    with self.subTest(bad_id=bad_id), self.assertRaises(WorkspaceError):
                        workspace.write(bad_id, b"data")
                link = workspace.root / "LINK001"
                try:
                    os.link(sentinel, link)
                except OSError:
                    link.write_bytes(b"not a hardlink")
                else:
                    with self.assertRaises(WorkspaceError):
                        workspace.delete_lineage("LINK001")
                self.assertEqual(sentinel.read_bytes(), b"keep")
                link.unlink()

    def test_delete_outside_root_is_refused_and_context_cleans_owned_root(self):
        workspace = SyntheticWorkspace(max_bytes=64)
        root = workspace.root
        with tempfile.TemporaryDirectory() as external:
            target = Path(external) / "keep.txt"
            target.write_bytes(b"keep")
            with self.assertRaises(WorkspaceError):
                workspace.delete_path(target)
            self.assertEqual(target.read_bytes(), b"keep")
        workspace.close()
        self.assertFalse(root.exists())
        with self.assertRaises(WorkspaceError):
            workspace.close()

    def test_partial_delete_failure_leaves_retryable_parent_and_truthful_bytes(self):
        with SyntheticWorkspace(max_bytes=64) as workspace:
            workspace.write("A_PARENT", b"parent")
            workspace.write("B_CHILD", b"first child", parents=("A_PARENT",))
            workspace.write("Z_CHILD", b"child", parents=("A_PARENT",))
            real_unlink = Path.unlink
            failed = {"once": False}

            def fail_child_once(path, *args, **kwargs):
                if path.name == "Z_CHILD" and not failed["once"]:
                    failed["once"] = True
                    raise OSError("fabricated delete failure")
                return real_unlink(path, *args, **kwargs)

            with patch.object(Path, "unlink", fail_child_once):
                with self.assertRaises(WorkspaceError):
                    workspace.delete_lineage("A_PARENT")
            self.assertTrue(workspace.root.joinpath("A_PARENT").exists())
            self.assertFalse(workspace.root.joinpath("B_CHILD").exists())
            self.assertTrue(workspace.root.joinpath("Z_CHILD").exists())
            self.assertEqual(workspace.current_bytes, len(b"parent") + len(b"child"))
            self.assertEqual(set(workspace.delete_lineage("A_PARENT")), {"A_PARENT", "Z_CHILD"})


if __name__ == "__main__":
    unittest.main()
