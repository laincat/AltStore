"""Exercise the GitHub release workflow with a local Git remote and a mocked GitHub CLI."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import publish_github_release as publisher


class GitHubReleaseTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.remote = self.root / "origin.git"
        self.work = self.root / "work"
        self.work.mkdir()
        saved = Path.cwd()
        self.addCleanup(os.chdir, saved)
        os.chdir(self.work)
        self.git("init", "-q", "--initial-branch=main")
        self.git("init", "-q", "--bare", str(self.remote))
        self.git("config", "user.name", "Offline Release Test")
        self.git("config", "user.email", "offline@example.invalid")
        self.git("config", "core.autocrlf", "false")
        self.git("remote", "add", "origin", str(self.remote))
        for name in publisher.SOURCE_FILES:
            Path(name).write_bytes(b'{"subtitle":"fixture","count":1}\n')
        self.old = self.commit("Published commit")
        self.git("tag", "latest", self.old)
        self.git("push", "-q", "origin", "main", "refs/tags/latest")
        self.repo = "offline/fixture"
        self.notes = self.root / "notes.md"
        self.release = {"body": publisher.release_notes(self.repo), "assets": self.assets()}
        self.head = self.old
        self.metadata_status = 0
        self.metadata_queries = 0
        self.writes = []
        self.upload_failures = []
        self.upload_hook = None
        self.real_run = subprocess.run
        commands = patch.object(publisher.subprocess, "run", side_effect=self.mock_command)
        commands.start()
        self.addCleanup(commands.stop)

    def git(self, *args):
        return subprocess.check_output(["git", *args], text=True).strip()

    def remote_sha(self, ref=publisher.TAG_REF):
        return self.git("--git-dir", str(self.remote), "rev-parse", ref)

    def commit(self, title):
        self.git("add", "--all")
        self.git("commit", "-qm", title)
        return self.git("rev-parse", "HEAD")

    def advance_main(self, change_subscription=True):
        if change_subscription:
            Path("apps.json").write_bytes(b'{"subtitle":"fixture","count":2}\n')
        else:
            Path("README.md").write_bytes(b'Docs only\n')
        self.head = self.commit("New production commit")
        self.git("push", "-q", "origin", "main")

    def assets(self):
        return [{"name": name, "digest": "sha256:" + hashlib.sha256(Path(name).read_bytes()).hexdigest()}
                for name in publisher.SOURCE_FILES]

    def mock_command(self, argv, **kwargs):
        if argv[0] != "gh":
            return self.real_run(argv, **kwargs)
        if argv[1] == "api":
            self.metadata_queries += 1
            return subprocess.CompletedProcess(argv, self.metadata_status, json.dumps(self.release), "")
        self.assertEqual(self.remote_sha(), self.head)
        self.writes.append(argv[1:])
        if argv[1:3] == ["release", "upload"]:
            names = argv[4:-1]
            failure = self.upload_failures.pop(0) if self.upload_failures else None
            completed = names[:failure[0]] if failure else names
            # Simulate deletion before replacement, including partial success.
            self.release["assets"] = [
                asset for asset in self.release["assets"] if asset["name"] not in names
            ] + [asset for asset in self.assets() if asset["name"] in completed]
            if self.upload_hook:
                self.upload_hook()
            if failure:
                return subprocess.CompletedProcess(argv, 1, "", f"HTTP {failure[1]} (fixture)")
        return subprocess.CompletedProcess(argv, 0, "", "")

    def test_changes_upload_only_changed_subscriptions_and_move_lightweight_tag(self):
        self.advance_main()
        publisher.publish(self.repo, self.notes)
        self.assertEqual(self.remote_sha(), self.head)
        self.assertEqual(self.git("--git-dir", str(self.remote), "cat-file", "-t", "latest"), "commit")
        self.assertEqual(self.git("--git-dir", str(self.remote), "show", "latest:apps.json"),
                         Path("apps.json").read_text(encoding="utf-8").strip())
        self.assertEqual(self.writes, [["release", "upload", "latest", "apps.json", "--clobber"]])
        self.assertEqual(self.metadata_queries, 2)

    def test_partial_transient_upload_retries_only_missing_asset(self):
        Path("apps-games.json").write_bytes(b'{"subtitle":"fixture","count":2}\n')
        self.advance_main()
        self.upload_failures = [(1, 500)]
        with patch.object(publisher.time, "sleep"):
            publisher.publish(self.repo, self.notes)
        self.assertEqual(self.writes, [
            ["release", "upload", "latest", "apps.json", "apps-games.json", "--clobber"],
            ["release", "upload", "latest", "apps-games.json", "--clobber"],
        ])
        self.assertEqual(publisher.pending_assets(self.release, {
            x["name"]: x["digest"] for x in self.assets()
        }), [])
        self.assertEqual(self.metadata_queries, 3)

    def test_transient_failure_does_not_retry_obsolete_ref(self):
        self.advance_main()
        self.upload_failures = [(0, 500)]
        self.upload_hook = lambda: self.git("--git-dir", str(self.remote), "update-ref",
                                            publisher.TAG_REF, self.old)
        with patch.object(publisher.time, "sleep"):
            with self.assertRaisesRegex(RuntimeError, "标签已变化"):
                publisher.publish(self.repo, self.notes)
        self.assertEqual(len(self.writes), 1)

    def test_nontransient_failure_is_not_retried(self):
        self.advance_main()
        self.upload_failures = [(0, 403)]
        with patch.object(publisher.time, "sleep") as sleep:
            with self.assertRaises(subprocess.CalledProcessError):
                publisher.publish(self.repo, self.notes)
        sleep.assert_not_called()
        self.assertEqual(len(self.writes), 1)

    def test_same_attachments_repair_stale_tag_without_upload(self):
        self.advance_main()
        self.release["assets"] = self.assets()
        publisher.publish(self.repo, self.notes)
        self.assertEqual(self.remote_sha(), self.head)
        self.assertEqual(self.writes, [])
        self.assertEqual(self.metadata_queries, 1)

    def test_unchanged_bytes_and_notes_skip_all_writes_even_if_main_has_docs_commit(self):
        self.advance_main(change_subscription=False)
        with patch.object(publisher, "remote_git", wraps=publisher.remote_git) as remote:
            publisher.publish(self.repo, self.notes)
        self.assertEqual(self.remote_sha(), self.old)
        self.assertTrue(all(call.args[0] == "ls-remote" for call in remote.call_args_list))
        self.assertFalse(self.notes.exists())
        self.assertEqual(self.writes, [])

    def test_stale_main_cannot_modify_first_party_release(self):
        self.advance_main()
        self.git("checkout", "--detach", self.old)
        with self.assertRaisesRegex(RuntimeError, "main"):
            publisher.publish(self.repo, self.notes)
        self.assertEqual(self.remote_sha(), self.old)
        self.assertEqual(self.metadata_queries, 0)

    def test_existing_nonancestor_or_annotated_tag_is_not_replaced(self):
        self.advance_main()
        stray = self.git("commit-tree", self.git("rev-parse", "HEAD^{tree}"), "-m", "Unrelated commit")
        self.git("--git-dir", str(self.remote), "fetch", "-q", str(self.work), stray)
        self.git("tag", "-a", "marked", self.old, "-m", "Annotated tag")
        self.git("push", "-q", "origin", "refs/tags/marked")
        for oid in (stray, self.remote_sha("refs/tags/marked")):
            with self.subTest(oid=oid):
                self.git("--git-dir", str(self.remote), "update-ref", publisher.TAG_REF, oid)
                with self.assertRaisesRegex(RuntimeError, "轻量祖先标签"):
                    publisher.publish(self.repo, self.notes)
                self.assertEqual(self.remote_sha(), oid)
        self.assertFalse(self.writes)

    def test_lease_rejects_tag_changed_between_precheck_and_push(self):
        self.advance_main()
        competing = self.git("commit-tree", self.git("rev-parse", "HEAD^{tree}"), "-p", self.old,
                             "-m", "Another publisher's tag")
        self.git("--git-dir", str(self.remote), "fetch", "-q", str(self.work), competing)
        actual = publisher.remote_git

        def move_first(*args):
            if args[0] == "push":
                self.git("--git-dir", str(self.remote), "update-ref", publisher.TAG_REF, competing)
            return actual(*args)

        with patch.object(publisher, "remote_git", side_effect=move_first):
            with self.assertRaises(subprocess.CalledProcessError):
                publisher.publish(self.repo, self.notes)
        self.assertEqual(self.remote_sha(), competing)
        self.assertEqual(self.remote_sha(publisher.MAIN_REF), self.head)
        self.assertFalse(self.writes)

    def test_only_an_explicit_404_can_create_and_it_uses_verified_tag(self):
        self.advance_main()
        self.metadata_status = 1
        for response in ({"message": "Unauthorized", "status": "401"}, {"message": "Bad gateway"},
                         {"message": "Server error", "status": 500}):
            self.release = response
            with self.assertRaisesRegex(RuntimeError, "状态未知"):
                publisher.publish(self.repo, self.notes)
            self.assertEqual(self.remote_sha(), self.old)
        self.assertFalse(self.writes)
        self.release = {"message": "Not Found", "status": "404"}
        self.git("--git-dir", str(self.remote), "update-ref", "-d", publisher.TAG_REF)
        publisher.publish(self.repo, self.notes)
        self.assertEqual(self.remote_sha(), self.head)
        self.assertEqual(len(self.writes), 1)
        self.assertEqual(self.writes[0][:3], ["release", "create", "latest"])
        self.assertIn("--verify-tag", self.writes[0])

    def test_refuses_upload_when_working_copy_does_not_match_commit(self):
        Path("apps.json").write_text("uncommitted", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "待发布文件与提交不一致"):
            publisher.publish(self.repo, self.notes)
        self.assertEqual(self.remote_sha(), self.old)
        self.assertFalse(self.writes)


if __name__ == "__main__":
    unittest.main()
