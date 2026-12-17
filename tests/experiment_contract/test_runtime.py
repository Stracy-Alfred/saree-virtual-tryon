"""Behaviour tests for fabricated-file and fixed-child lifecycle only."""

import subprocess
import threading
import unittest
from unittest.mock import patch

from experiments.harness.runtime import SyntheticRunner


class RunnerTests(unittest.TestCase):
    def test_complete_child_returns_real_exit_status_and_simulation_label(self):
        result = SyntheticRunner().run("complete", deadline_s=2.0)
        self.assertEqual(getattr(result, "status", None), "completed")
        self.assertEqual(result.returncode, 0)
        self.assertTrue(result.child_exited)
        self.assertIs(result.simulated, True)

    def test_fixed_failure_is_not_reported_as_completion(self):
        result = SyntheticRunner().run("fail", deadline_s=2.0)
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.returncode, 7)
        self.assertTrue(result.child_exited)

    def test_timeout_kills_and_reaps_the_actual_wait_child(self):
        children = []
        real_popen = subprocess.Popen

        def launch(*args, **kwargs):
            child = real_popen(*args, **kwargs)
            children.append(child)
            return child

        with patch("experiments.harness.runtime.subprocess.Popen", side_effect=launch):
            result = SyntheticRunner().run("wait", deadline_s=0.25)
        self.assertEqual(result.status, "timeout")
        self.assertTrue(result.child_exited)
        self.assertIsNotNone(children[0].poll())
        self.assertNotEqual(result.returncode, 0)

    def test_cancellation_kills_the_actual_wait_child(self):
        cancelled = threading.Event()
        timer = threading.Timer(0.2, cancelled.set)
        timer.start()
        try:
            result = SyntheticRunner().run("wait", deadline_s=2.0,
                                           cancel_event=cancelled)
        finally:
            timer.cancel()
            timer.join()
        self.assertEqual(result.status, "cancelled")
        self.assertTrue(result.child_exited)
        self.assertNotEqual(result.returncode, 0)

    def test_an_arbitrary_command_mode_is_rejected_without_execution(self):
        with self.assertRaises(ValueError):
            SyntheticRunner().run("python -c print('forbidden')", deadline_s=2.0)


if __name__ == "__main__":
    unittest.main()
