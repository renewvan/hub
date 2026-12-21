import re
import unittest
from pathlib import Path

DEPLOY = (Path(__file__).resolve().parent / "deploy.sh").read_text()


class DeployTest(unittest.TestCase):
    def test_remote_exec_never_reads_the_script_from_stdin(self):
        # The remote steps reach bash through stdin (`ssh … bash -s <<REMOTE`): a `docker compose
        # exec` that keeps stdin swallows every line after it, and the deploy still "completes".
        remote = DEPLOY.split("bash -s <<REMOTE", 1)[1].split("\nREMOTE\n", 1)[0]
        execs = [
            line for line in remote.splitlines() if re.search(r"docker compose (exec|run)\b", line)
        ]
        self.assertTrue(execs)
        for line in execs:
            self.assertIn("</dev/null", line)


if __name__ == "__main__":
    unittest.main()
