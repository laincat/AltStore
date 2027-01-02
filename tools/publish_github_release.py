#!/usr/bin/env python3
"""Publish the subscriptions and keep the fixed GitHub release tag on their commit."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from split_sources import SOURCE_FILES

TAG = "latest"
TAG_REF = f"refs/tags/{TAG}"
MAIN_REF = "refs/heads/main"


def git(*args):
    return subprocess.check_output(["git", *args], text=True, encoding="utf-8").strip()


def remote_git(*args):
    return git("-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential", *args)


def remote_refs():
    refs = remote_git("ls-remote", "--refs", "origin", MAIN_REF, TAG_REF)
    return {name: oid for oid, name in (line.split() for line in refs.splitlines())}


def check_main(refs, head):
    if refs.get(MAIN_REF) != head:
        raise RuntimeError("远端 main 已前进，跳过本轮 GitHub Release 发布")


def check_refs(head, expected):
    refs = remote_refs()
    check_main(refs, head)
    if refs.get(TAG_REF, "") != expected:
        raise RuntimeError("远端 latest 标签已变化，停止发布")


def release_metadata(repo):
    request = subprocess.run(["gh", "api", f"repos/{repo}/releases/tags/{TAG}"],
                             capture_output=True, text=True, encoding="utf-8")
    try:
        data = json.loads(request.stdout)
    except ValueError:
        data = None
    if request.returncode:
        if isinstance(data, dict) and str(data.get("status")) == "404":
            return None
        raise RuntimeError("读取 GitHub Release 失败，发行状态未知")
    if not isinstance(data, dict) or not isinstance(data.get("assets"), list):
        raise RuntimeError("GitHub Release 元数据缺少附件列表")
    return data


def pending_assets(release, desired):
    assets = {asset.get("name"): asset.get("digest") for asset in release["assets"]} if release else {}
    return [name for name, digest in desired.items() if assets.get(name) != digest]


def upload_changed_assets(repo, head, expected, desired, changed):
    # --clobber can delete an old asset before a transient API error interrupts
    # its replacement. Refresh metadata before retrying, never re-upload an
    # already matching asset, and reject an obsolete publishing commit.
    for attempt in range(3):
        check_refs(head, expected)
        command = ["gh", "release", "upload", TAG, *changed, "--clobber"]
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
        if result.returncode:
            if not re.search(r"\bHTTP (408|429|500|502|503|504)\b", result.stderr or ""):
                raise subprocess.CalledProcessError(result.returncode, command,
                                                    output=result.stdout, stderr=result.stderr)
            print(f"GitHub Release 附件上传暂时失败：{result.stderr.strip()}", file=sys.stderr)
        if result.returncode or attempt:
            time.sleep(2 ** (attempt + 1))
        check_refs(head, expected)
        release = release_metadata(repo)
        if release is None:
            raise RuntimeError("上传后 GitHub Release 不存在，停止发布")
        changed = pending_assets(release, desired)
        if not changed:
            return
        if not result.returncode:
            # A successful CLI response is not proof: allow metadata to settle
            # once, then stop rather than clobbering freshly uploaded files.
            time.sleep(2)
            check_refs(head, expected)
            release = release_metadata(repo)
            if release is not None and not pending_assets(release, desired):
                return
            raise RuntimeError("上传成功但 GitHub Release 附件摘要未匹配")
    raise RuntimeError("GitHub Release 附件重试后仍缺失或摘要不匹配：" + ", ".join(changed))


def release_notes(repo):
    links = []
    for filename in SOURCE_FILES:
        path = Path(filename)
        label = "全部应用" if filename == "apps.json" else json.loads(path.read_bytes()).get("subtitle") or filename
        links.append(f"- [{label}](https://github.com/{repo}/releases/download/{TAG}/{filename})")
    return f"固定 tag `{TAG}` 提供总源和分类订阅：\n\n" + "\n".join([*links[1:], links[0]]) + "\n"


def publish(repo, notes_file):
    head = git("rev-parse", "HEAD")
    refs = remote_refs()
    check_main(refs, head)
    old = refs.get(TAG_REF, "")
    if old:
        try:
            valid = git("cat-file", "-t", old) == "commit" and git("merge-base", old, head) == old
        except subprocess.CalledProcessError as exc:
            raise RuntimeError("无法确认远端 latest 是当前发布提交的轻量祖先标签") from exc
        if not valid:
            raise RuntimeError("远端 latest 必须是当前发布提交的轻量祖先标签")

    for filename in SOURCE_FILES:
        if git("hash-object", "--no-filters", "--", filename) != git("rev-parse", f"{head}:{filename}"):
            raise RuntimeError(f"待发布文件与提交不一致：{filename}")

    release = release_metadata(repo)
    desired = {name: "sha256:" + hashlib.sha256(Path(name).read_bytes()).hexdigest()
               for name in SOURCE_FILES}
    changed = pending_assets(release, desired)
    notes = release_notes(repo)
    notes_changed = release is None or (release.get("body") or "").replace("\r\n", "\n").rstrip("\n") != notes.rstrip("\n")
    # If a partial publish uploaded matching bytes, the tag may still expose old blobs.
    tag_differs = old != head and (not old or bool(git("diff", "--name-only", old, head, "--", *SOURCE_FILES)))
    move_tag = old != head and (bool(changed) or tag_differs)
    if release is not None and not (move_tag or changed or notes_changed):
        print("标签所含订阅、Release 附件和发行说明均一致")
        return

    if notes_changed:
        notes_file.write_bytes(notes.encode("utf-8"))
    check_refs(head, old)
    if move_tag:
        # Git requires an explicit lease to move an existing tag, even to a descendant.
        # Push only this ref and let the server compare the expected old object.
        remote_git("push", "--no-follow-tags", "--no-recurse-submodules",
                   f"--force-with-lease={TAG_REF}:{old}", "origin", f"{head}:{TAG_REF}")
        check_refs(head, head)
    expected = head if move_tag else old

    if release is None:
        subprocess.run(["gh", "release", "create", TAG, *SOURCE_FILES, "--verify-tag",
                        "--title", "最新源文件（滚动更新）", "--notes-file", str(notes_file), "--latest"], check=True)
    else:
        if changed:
            upload_changed_assets(repo, head, expected, desired, changed)
        if notes_changed:
            if changed:
                check_refs(head, expected)
            subprocess.run(["gh", "release", "edit", TAG, "--notes-file", str(notes_file)], check=True)
    check_refs(head, expected)


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    notes_file = Path(os.environ["RUNNER_TEMP"]) / "release-notes.md"
    try:
        publish(repo, notes_file)
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"GitHub Release 发布停止：{exc}", file=sys.stderr)
        return 1
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write(f"url=https://github.com/{repo}/releases/tag/{TAG}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
