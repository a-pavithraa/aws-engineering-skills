"""The routing runner must not count a crashed or empty session as a pass."""

import importlib.util
import json
import unittest
from pathlib import Path

RUNNER = Path(__file__).resolve().parents[1] / "fixtures" / "triggering" / "run.py"
spec = importlib.util.spec_from_file_location("triggering_run", RUNNER)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

FINISHED = json.dumps({"type": "result", "total_cost_usd": 0.01})


class ExecutionErrorTest(unittest.TestCase):
    def test_a_finished_session_is_no_error(self):
        self.assertEqual("", run.execution_error(FINISHED, 0))

    def test_a_result_that_is_an_error_is_an_error_unless_it_only_ran_out_of_turns(self):
        failed = json.dumps({"type": "result", "is_error": True, "subtype": "error_during_execution"})
        capped = json.dumps({"type": "result", "is_error": True, "subtype": "error_max_turns"})

        self.assertEqual("session ended in an error (error_during_execution)", run.execution_error(failed, 0))
        self.assertEqual("", run.execution_error(capped, 0))

    def test_timeout_nonzero_exit_and_empty_transcript_are_errors(self):
        for stream, returncode, expected in [(FINISHED, None, "timed out"), (FINISHED, 1, "claude exited 1"),
                                             ("", 0, "no result in the transcript")]:
            with self.subTest(expected=expected):
                self.assertEqual(expected, run.execution_error(stream, returncode))


if __name__ == "__main__":
    unittest.main()
