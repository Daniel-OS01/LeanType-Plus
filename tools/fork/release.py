#!/usr/bin/env python3
"""Helpers of .github/workflows/fork-release.yml: merge a new upstream release into this fork and release it.

  release.py plan      decide whether a release is due, merge upstream when needed, check that no fork change got lost,
                       and write the release notes to $NOTES
  release.py tests     print the gradle --tests arguments

Needs a clone with full history, a remote "upstream" (fetched, with tags) and the fork as "origin".
Tests: python3 tools/fork/test_release.py
"""
import collections
import os
import pathlib
import re
import subprocess
import sys

UPSTREAM_TAG = re.compile(r"v\d+\.\d+\.\d+")       # v4.4.7, a stable upstream release
FORK_TAG = re.compile(r"v(\d+\.\d+\.\d+)\.(\d+)")  # v4.4.7.2, second release of this fork based on 4.4.7
# a change outside of these does not change the app
APP_PATHS = ["app", "build.gradle.kts", "settings.gradle", "gradle", "gradle.properties", "tools/fork/res", "tools/fork/fork.init.gradle"]


class Stop(Exception):
    """An expected reason not to release. The text goes to the notification."""


def git(*args, check=True):
    result = subprocess.run(["git", *args], capture_output=True, text=True, errors="replace")
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip() or result.stdout.strip()}")
    return result


def out(*args):
    return git(*args).stdout.strip()


def version_key(tag):
    return [int(n) for n in re.findall(r"\d+", tag)]


def newest(tags, pattern):
    return max((t for t in tags if pattern.fullmatch(t)), key=version_key, default=None)


def is_ancestor(old, new):
    return git("merge-base", "--is-ancestor", old, new, check=False).returncode == 0


def diff_lines(base, head):
    """Added and removed lines with their counts. Per line, not per file, so that a moved file is not a loss."""
    lines = collections.Counter()
    in_hunk = False
    for line in out("diff", "--no-color", "--no-ext-diff", base, head).split("\n"):
        if line.startswith("diff --git "):
            in_hunk = False
        elif line.startswith("@@"):
            in_hunk = True
        elif in_hunk and line[:1] in ("+", "-") and line[1:].strip():
            lines[line[0] + line[1:].strip()] += 1
    return lines


def fork_patch(commit):
    """What the fork changes compared to the upstream state it is based on"""
    return diff_lines(out("merge-base", commit, "upstream/main"), commit)


def lost_lines(before, after):
    return list((before - after).elements())


def base_version(commit="HEAD"):
    match = re.search(r'versionName = "(\d+\.\d+\.\d+)"', out("show", f"{commit}:app/build.gradle.kts"))
    if not match:
        raise Stop("versionName was not found in app/build.gradle.kts")
    return match.group(1)


def merge_upstream(tag):
    before = fork_patch("HEAD")
    merge = git("merge", "--no-ff", "-m", f"Merge upstream release {tag}", tag, check=False)
    if merge.returncode != 0:
        files = out("diff", "--name-only", "--diff-filter=U").split()
        git("merge", "--abort", check=False)
        if not files:
            raise RuntimeError(merge.stderr or merge.stdout)
        raise Stop(f"{tag} changes the same lines as this fork. Files to resolve by hand:\n" + "\n".join(f"- `{f}`" for f in files))
    lost = lost_lines(before, fork_patch("HEAD"))
    if lost:
        shown = "\n".join(lost[:40])
        raise Stop(f"{tag} merges without a conflict, but {len(lost)} changed lines of this fork are gone "
                   f"(also happens when upstream takes over a change):\n```diff\n{shown}\n```")


def plan(force):
    fork_tags = [t for t in out("tag").split() if FORK_TAG.fullmatch(t)]
    upstream_tag = newest(out("tag", "--merged", "upstream/main").split(), UPSTREAM_TAG)
    if not upstream_tag:
        raise RuntimeError("no upstream release tag found")
    last = newest(fork_tags, FORK_TAG)
    start = out("rev-parse", "HEAD")
    needs_merge = not is_ancestor(upstream_tag, "HEAD")
    changed = not last or git("diff", "--quiet", last, "HEAD", "--", *APP_PATHS, check=False).returncode != 0
    result = {"upstream_tag": upstream_tag, "main_sha": start, "release": "false"}
    if not (needs_merge or changed or force):
        print(f"Nothing new: {last} is up to date with {upstream_tag}")
        return result
    if needs_merge:
        merge_upstream(upstream_tag)
    version = base_version()
    revisions = [int(FORK_TAG.fullmatch(t).group(2)) for t in fork_tags if FORK_TAG.fullmatch(t).group(1) == version]
    revision = max(revisions, default=0) + 1
    result |= {"release": "true", "merged_sha": out("rev-parse", "HEAD"), "revision": str(revision),
               "tag": f"v{version}.{revision}", "previous_tag": last or ""}
    return result


def test_arguments(workflow_text, changed_files):
    """The tests upstream runs on CI, and every test this fork adds or changes"""
    upstream = re.findall(r"--tests (\S+)", workflow_text)
    if not upstream:
        raise RuntimeError("no --tests in build-test-auto.yml, upstream changed how it runs tests")
    own = []
    for file in changed_files:
        match = re.fullmatch(r"app/src/(?:test|testStandard)/java/(.+Test)\.(?:kt|java)", file)
        if match:
            own.append(match.group(1).replace("/", "."))
    return [arg for name in dict.fromkeys(upstream + own) for arg in ("--tests", name)]


def notes(upstream_tag):
    base = out("merge-base", "HEAD", "upstream/main")
    own = out("log", "--no-merges", "--format=- %s (%h)", "upstream/main..HEAD", "--", "app").split("\n")
    text = [f"LeanType {base_version()} with the changes of this fork. Built and tested automatically.", "",
            "### Changes of this fork", *(own if any(own) else ["- none"]), ""]
    extra = out("log", "--no-merges", "--format=- %s", f"{upstream_tag}..{base}", "--", "app")
    if extra:
        text += [f"### Upstream changes after {upstream_tag}", extra, ""]
    code = re.search(r"versionCode = (\d+)", out("show", "HEAD:app/build.gradle.kts"))
    changelog = pathlib.Path(f"fastlane/metadata/android/en-US/changelogs/{code.group(1)}.txt") if code else None
    if changelog and changelog.exists():
        text += [f"### New in LeanType {base_version()}", changelog.read_text().strip(), ""]
    text.append(f"Upstream release: https://github.com/LeanBitLab/LeanType/releases/tag/{upstream_tag}")
    return "\n".join(text)


def write_output(values):
    path = os.environ.get("GITHUB_OUTPUT")
    with open(path, "a") if path else sys.stdout as f:
        for key, value in values.items():
            f.write(f"{key}<<__END__\n{value}\n__END__\n")


def main():
    command = sys.argv[1]
    if command == "plan":
        try:
            result = plan(force="--force" in sys.argv)
        except Stop as reason:
            write_output({"reason": reason})
            sys.exit(f"Stopped: {reason}")
        print(result)
        write_output(result)
        if result["release"] == "true" and os.environ.get("NOTES"):
            pathlib.Path(os.environ["NOTES"]).write_text(notes(result["upstream_tag"]))
    elif command == "tests":
        changed = out("diff", "--name-only", "--diff-filter=d", out("merge-base", "HEAD", "upstream/main"), "HEAD").split("\n")
        print(" ".join(test_arguments(pathlib.Path(".github/workflows/build-test-auto.yml").read_text(), changed)))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
