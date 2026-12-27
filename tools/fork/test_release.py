#!/usr/bin/env python3
"""Runs release.py on small throwaway repositories: python3 tools/fork/test_release.py"""
import os
import pathlib
import subprocess
import tempfile
import unittest

import release

GRADLE = 'versionCode = {code}\nversionName = "{name}"\n'
CODE = "\n".join(f"line {i}" for i in range(40)) + "\n"


def run(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        for key in [k for k in os.environ if k.startswith("GIT_")]:
            del os.environ[key]
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        self.up, self.fork = pathlib.Path(temp.name, "up"), pathlib.Path(temp.name, "fork")
        self.up.mkdir()
        run(self.up, "init", "-q", "-b", "main")
        self.identity(self.up)
        self.upstream_release("4.4.6", {"app/Code.kt": CODE})
        run(temp.name, "clone", "-q", "-o", "upstream", str(self.up), str(self.fork))
        self.identity(self.fork)
        os.chdir(self.fork)
        self.commit(self.fork, {"app/Code.kt": CODE.replace("line 5\n", "fork 5\n")}, "fork change")

    def identity(self, repo):
        run(repo, "config", "user.name", "t")
        run(repo, "config", "user.email", "t@example.com")
        run(repo, "config", "commit.gpgsign", "false")

    def commit(self, repo, files, message):
        for name, text in files.items():
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        run(repo, "add", "-A")
        run(repo, "commit", "-q", "--allow-empty", "-m", message)

    def upstream_release(self, version, files):
        gradle = GRADLE.format(code=version.replace(".", "") + "0", name=version)
        self.commit(self.up, {"app/build.gradle.kts": gradle, **files}, version)
        run(self.up, "tag", "v" + version)
        if self.fork.exists():
            run(self.fork, "fetch", "-q", "--tags", "upstream")

    def test_first_release_then_nothing_new(self):
        result = release.plan(False)
        self.assertEqual(("true", "v4.4.6.1"), (result["release"], result["tag"]))
        run(self.fork, "tag", "v4.4.6.1")
        self.assertEqual("false", release.plan(False)["release"])
        self.assertEqual("v4.4.6.2", release.plan(True)["tag"])

    def test_docs_change_is_no_release_but_app_change_is(self):
        run(self.fork, "tag", "v4.4.6.1")
        self.commit(self.fork, {"README.md": "x"}, "docs")
        self.assertEqual("false", release.plan(False)["release"])
        self.commit(self.fork, {"app/New.kt": "x"}, "app")
        self.assertEqual("v4.4.6.2", release.plan(False)["tag"])

    def test_new_upstream_release_keeps_fork_change(self):
        run(self.fork, "tag", "v4.4.6.1")
        self.upstream_release("4.4.10", {"app/Code.kt": CODE.replace("line 30\n", "up 30\n")})
        result = release.plan(False)
        self.assertEqual("v4.4.10.1", result["tag"])
        text = pathlib.Path("app/Code.kt").read_text()
        self.assertIn("fork 5\n", text)
        self.assertIn("up 30\n", text)
        self.assertTrue(release.is_ancestor("v4.4.10", "HEAD"))

    def test_beta_and_unreleased_commits_are_ignored(self):
        run(self.fork, "tag", "v4.4.6.1")
        self.commit(self.up, {"app/Code.kt": CODE + "beta\n"}, "beta")
        run(self.up, "tag", "beta-447-1")
        run(self.fork, "fetch", "-q", "--tags", "upstream")
        self.assertEqual("false", release.plan(False)["release"])

    def test_conflict_names_the_file_and_leaves_a_clean_tree(self):
        self.upstream_release("4.4.7", {"app/Code.kt": CODE.replace("line 5\n", "up 5\n")})
        with self.assertRaisesRegex(release.Stop, "app/Code.kt"):
            release.plan(False)
        self.assertEqual("", release.out("status", "--porcelain"))

    def test_lost_fork_change_stops(self):
        # upstream made the same change: git merges it silently and the fork no longer differs
        self.upstream_release("4.4.7", {"app/Code.kt": CODE.replace("line 5\n", "fork 5\n")})
        with self.assertRaisesRegex(release.Stop, "fork 5"):
            release.plan(False)

    def test_test_arguments(self):
        args = release.test_arguments("run: >\n --tests a.B\n --tests a.C\n",
                                      ["app/src/test/java/a/C" + ".kt", "app/src/test/java/x/NewTest.kt", "app/src/main/java/a/NoTest.kt"])
        self.assertEqual(["--tests", "a.B", "--tests", "a.C", "--tests", "x.NewTest"], args)
        with self.assertRaises(RuntimeError):
            release.test_arguments("nothing", [])

    def test_notes_list_fork_changes(self):
        self.assertIn("- fork change (", release.notes("v4.4.6"))


if __name__ == "__main__":
    unittest.main()
