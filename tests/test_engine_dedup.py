import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
from engine_dedup import classify, decide  # noqa: E402

A, B = "check owner/repo auto-patch.yml {\"package\":\"a\"}", "check owner/repo auto-patch.yml {\"package\":\"b\"}"


def job(name, status, conclusion=None):
    return {"name": name, "status": status, "conclusion": conclusion}


class ClassifyTest(unittest.TestCase):
    def test_roles(self):
        self.assertEqual(classify([job(A, "in_progress")]), "undecided")
        self.assertEqual(classify([job(A, "completed", "success"), job("build", "in_progress")]), "builder")
        self.assertEqual(classify([job(A, "completed", "success"), job("build", "queued")]), "builder")
        self.assertEqual(classify([job(A, "completed", "success"), job("build", "completed", "skipped"),
                                   job("wait", "in_progress")]), "joiner")
        self.assertEqual(classify([job(A, "completed", "success"), job("build", "completed", "failure")]), "failed")
        self.assertEqual(classify([job(A, "completed", "failure")]), "failed")


class DecideTest(unittest.TestCase):
    def test_nobody_else_builds(self):
        self.assertEqual(decide(10, A, False, []), ("build", None))

    def test_engine_already_built(self):
        self.assertEqual(decide(10, A, True, []), ("ready", None))

    def test_join_running_build_with_other_package(self):
        self.assertEqual(decide(10, B, False, [{"id": 5, "role": "builder", "key": A}]), ("join", 5))

    def test_same_package_already_requested(self):
        self.assertEqual(decide(10, A, False, [{"id": 5, "role": "builder", "key": A}]), ("duplicate", 5))
        self.assertEqual(decide(10, A, False, [{"id": 7, "role": "joiner", "key": A},
                                               {"id": 5, "role": "builder", "key": B}]), ("duplicate", 7))

    def test_same_package_on_failed_run_is_not_a_duplicate(self):
        self.assertEqual(decide(10, A, False, [{"id": 5, "role": "failed", "key": A}]), ("build", None))

    def test_simultaneous_start_older_run_wins(self):
        self.assertEqual(decide(10, B, False, [{"id": 5, "role": "undecided", "key": A}]), ("wait", None))
        self.assertEqual(decide(5, A, False, [{"id": 10, "role": "undecided", "key": B}]), ("build", None))

    def test_duplicate_of_newer_run_that_already_decided(self):
        # e.g. an old run re-run while a newer run already builds for the same package
        self.assertEqual(decide(3, A, False, [{"id": 10, "role": "builder", "key": A}]), ("duplicate", 10))

    def test_newer_undecided_same_package_is_not_our_duplicate(self):
        self.assertEqual(decide(5, A, False, [{"id": 10, "role": "undecided", "key": A}]), ("build", None))


if __name__ == "__main__":
    unittest.main()
