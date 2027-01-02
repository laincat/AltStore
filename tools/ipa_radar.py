#!/usr/bin/env python3
"""Discover and review candidate IPAs. Never writes the install catalog or posts issues."""
import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import urllib.parse as u
import urllib.request

import build_source as b

ROOT = Path(__file__).resolve().parents[1]
# Source feeds provide leads only. Author-provided sources have explicit allowed origins.
SOURCES = {
    "altgallery": "https://raw.githubusercontent.com/bebound/AltGallery/master/all-apps.json",
    "lemonx": "https://ltchipotle.codeberg.page/LemoNX.Binaries/source.json",
    "mikebuilds": "https://mikevillarroel.github.io/mikebuilds-source/source.json",
}
QUERIES = ("topic:ipa archived:false stars:>=5", "topic:sideloading archived:false stars:>=5",
           "topic:ios-app language:Swift archived:false stars:>=30",
           "ipa ios in:name,description archived:false stars:>=5")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
DIGEST = re.compile(r"(?:sha256:)?([a-f0-9]{64})", re.I)
OTHER_PLATFORM = re.compile(r"(?:tvos|apple[-_. ]?tv|watchos|macos|visionos|simulator|debug|catalyst)", re.I)
MAX_ASSET = 1024 * 1024 * 1024
MAX_FEED = 8 * 1024 * 1024
MAX_FULL = 160 * 1024 * 1024
TOTAL_FULL = 384 * 1024 * 1024


def repo_key(value):
    return value.casefold() if isinstance(value, str) and REPO.fullmatch(value) else None


def release_location(url):
    """Only direct release asset paths; reject query/fragment, alternate hosts and encoded path tricks."""
    if not isinstance(url, str):
        return None
    try:
        p = b.https_url(url)
        if p.query or p.fragment or p.hostname not in {"github.com", "codeberg.org"}:
            return None
        parts = [u.unquote(x) for x in p.path.split("/")[1:]]
        if len(parts) != 6 or parts[2:4] != ["releases", "download"] or any(
                not x or x in {".", ".."} or "/" in x or "\\" in x for x in parts):
            return None
        repo = "/".join(parts[:2]); name = parts[5]
        if not repo_key(repo) or not name.lower().endswith(".ipa") or OTHER_PLATFORM.search(name):
            return None
        return p.hostname, repo, parts[4], name
    except (TypeError, ValueError, AttributeError):
        return None


def safe_source_asset(source, url):
    loc = release_location(url)
    if loc:
        if loc[0] == "github.com" and source in {"altgallery", "mikebuilds"} and (source != "mikebuilds" or loc[1].casefold().startswith("mikevillarroel/")):
            return loc
        if source == "lemonx" and loc[0] == "codeberg.org" and loc[1].casefold() == "ltchipotle/lemonx.binaries":
            return loc
    # MikeBuilds also publishes one IPA in its own raw repository. A mutable raw URL is not a release.
    if source == "mikebuilds" and isinstance(url, str) and re.fullmatch(
            r"https://raw\.githubusercontent\.com/mikevillarroel/mikebuilds-source/main/releases/[A-Za-z0-9_.+-]+\.ipa", url):
        return "raw.githubusercontent.com", "mikevillarroel/mikebuilds-source", "main", url.rsplit("/", 1)[-1]
    return None


def feed_json(url):
    data, _ = b.fetch(url, timeout=18)
    if len(data) > MAX_FEED:
        raise ValueError("oversized source")
    result = json.loads(data)
    if not isinstance(result, dict) or not isinstance(result.get("apps"), list):
        raise ValueError("invalid source format")
    return result


def source_rows(source, data):
    """Only the first advertised install release for each entry. No arbitrary notes or script execution."""
    rows = []
    for app in data["apps"][:1000]:
        if not isinstance(app, dict):
            continue
        vs = app.get("versions")
        v = vs[0] if isinstance(vs, list) and vs and isinstance(vs[0], dict) else app
        url = v.get("downloadURL") or app.get("downloadURL")
        loc = safe_source_asset(source, url)
        if not loc:
            continue
        rows.append({"source": source, "host": loc[0], "repo": loc[1], "tag": loc[2], "name": loc[3],
                     "url": url, "declaredBundle": app.get("bundleIdentifier"),
                     "declaredVersion": v.get("version"), "declaredBuild": v.get("buildVersion") or v.get("buildNumber"),
                     "declaredMinOS": v.get("minOSVersion"), "declaredSize": v.get("size"),
                     "declaredDigest": v.get("sha256") or v.get("assetDigest")})
    return rows


def available_asset(repo, a):
    d = a.get("browser_download_url")
    loc = release_location(d)
    return (loc and loc[0] == "github.com" and loc[1].casefold() == repo.casefold()
            and loc[3] == a.get("name") and a.get("state") == "uploaded"
            and type(a.get("size")) is int and 0 < a["size"] <= MAX_ASSET)


def release_candidates(repo, releases, limit=2):
    """Newest relevant release, retain multiple variants as separate review rows, never pick a tvOS asset."""
    for rel in releases:
        if not isinstance(rel, dict) or rel.get("draft") or not rel.get("published_at"):
            continue
        matches = [a for a in rel.get("assets", []) if isinstance(a, dict) and available_asset(repo, a)
                   and release_location(a["browser_download_url"])[2] == rel.get("tag_name")]
        if matches:
            return [(rel, a, len(matches)) for a in matches[:limit]]
    return []


def normalize_digest(value):
    m = DIGEST.fullmatch(value) if isinstance(value, str) else None
    return m[1].lower() if m else None


def read_metadata(url, size):
    _, headers = b.fetch(url, 0, 0, timeout=15)
    total = int(headers["Content-Range"].rsplit("/", 1)[-1])
    if not (0 < total <= MAX_ASSET) or (size is not None and total != size):
        raise b.InvalidIPA("asset size mismatch")
    return b.probe_ipa_metadata(total, lambda start, end: b.fetch(url, start, end, timeout=15)[0], require_ios_platform=True)


def full_archive(url, size, digest=None, blob=None):
    """Hash and parse the same downloaded bytes; never execute or retain the IPA."""
    if not (type(size) is int and 0 < size <= MAX_FULL and (digest or blob)):
        raise ValueError("full check budget")
    with tempfile.TemporaryFile() as f:
        with b.open_url(urllib.request.Request(url, headers={**b.UA, "Accept-Encoding": "identity"}), timeout=25) as r:
            if r.status != 200 or r.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise ValueError("unexpected asset response")
            sha = hashlib.sha256(); n = 0
            git_sha = hashlib.sha1(f"blob {size}\0".encode(), usedforsecurity=False) if blob else None
            while block := r.read(1024 * 1024):
                n += len(block)
                if n > size:
                    raise b.InvalidIPA("asset size mismatch")
                sha.update(block); f.write(block)
                if git_sha is not None: git_sha.update(block)
        if n != size or (digest and sha.hexdigest() != digest) or (git_sha is not None and git_sha.hexdigest() != blob):
            raise b.InvalidIPA("asset size or content hash mismatch")
        def ranged(start, end):
            f.seek(start); return f.read(end-start+1)
        return b.probe_ipa_metadata(n, ranged, require_ios_platform=True), sha.hexdigest()


def full_metadata(url, size, digest):
    return full_archive(url, size, digest=digest)[0]


def full_git_blob(url, size, blob):
    return full_archive(url, size, blob=blob)


def pin_author_raw(row, api=b.gh_json):
    """Bind an explicitly allowed raw file to an immutable Git commit and blob identity."""
    if row.get("source") != "mikebuilds" or safe_source_asset("mikebuilds", row.get("url")) != (
            "raw.githubusercontent.com", "mikevillarroel/mikebuilds-source", "main", row.get("name")):
        raise ValueError("raw source outside allowlist")
    path = "releases/" + row["name"]
    branch = api("https://api.github.com/repos/mikevillarroel/mikebuilds-source/branches/main", timeout=18)["commit"]
    commit, tree = branch["sha"], branch["commit"]["tree"]["sha"]
    if not all(re.fullmatch(r"[a-f0-9]{40}", x) for x in (commit, tree)):
        raise ValueError("invalid Git object identity")
    files = api(f"https://api.github.com/repos/mikevillarroel/mikebuilds-source/git/trees/{tree}?recursive=1", timeout=18)
    if files.get("truncated"): raise ValueError("incomplete upstream tree")
    matches = [f for f in files["tree"] if f.get("path") == path and f.get("type") == "blob" and f.get("mode") == "100644"]
    if len(matches)!=1 or not re.fullmatch(r"[a-f0-9]{40}", matches[0].get("sha", "")):
        raise ValueError("upstream raw file not found")
    f=matches[0]
    if type(f.get("size")) is not int or not 0 < f["size"] <= MAX_ASSET:
        raise ValueError("invalid upstream blob size")
    return dict(row, declaredURL=row["url"], url=f"https://raw.githubusercontent.com/mikevillarroel/mikebuilds-source/{commit}/{path}",
                size=f["size"], gitCommit=commit, gitBlob=f["sha"], provenance="author_git_blob")


def review(row, budget, existing_bundles, *, metadata=read_metadata, full=full_metadata, full_blob=full_git_blob):
    """Status only, not a safety attestation or approval for installation."""
    data = dict(row)
    size = row.get("size"); digest = normalize_digest(row.get("digest"))
    declared_digest = normalize_digest(row.get("declaredDigest"))
    if row.get("digest") and not digest:
        return dict(data, status="rejected", reason="invalid GitHub asset hash")
    if row.get("declaredDigest") and not declared_digest:
        return dict(data, status="rejected", reason="invalid declared hash")
    if declared_digest and digest and declared_digest != digest:
        return dict(data, status="rejected", reason="source and asset hashes differ")
    digest = digest or declared_digest
    if row.get("declaredSize") is not None and size is not None and row["declaredSize"] != size:
        return dict(data, status="rejected", reason="source and asset sizes differ")
    try:
        blob = row.get("gitBlob")
        use_full = bool(digest and type(size) is int and 0 < size <= MAX_FULL and size <= budget[0])
        use_blob = bool(not use_full and isinstance(blob,str) and re.fullmatch(r"[a-f0-9]{40}",blob)
                        and type(size) is int and 0 < size <= MAX_FULL and size <= budget[0])
        if use_full:
            budget[0] -= size
            meta = full(row["url"], size, digest)
        elif use_blob:
            budget[0] -= size
            meta, digest = full_blob(row["url"], size, blob)
        else:
            meta = metadata(row["url"], size)
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,2}", meta["minOSVersion"]):
            raise b.InvalidIPA("invalid minimum OS")
        for k, field in (("declaredBundle", "bundleIdentifier"), ("declaredVersion", "version"),
                         ("declaredBuild", "buildVersion"), ("declaredMinOS", "minOSVersion")):
            if row.get(k) is not None and str(row[k]) != str(meta[field]):
                raise b.InvalidIPA(f"{k} differs from Info.plist")
        status = "digest_verified" if use_full else "blob_verified" if use_blob else "metadata_verified"
        if meta["bundleIdentifier"].casefold() in existing_bundles:
            status = "bundle_conflict"
        return dict(data, **meta, status=status, sha256=digest, digestChecked=use_full, gitBlobChecked=use_blob,
                    reason="existing bundle" if status == "bundle_conflict" else "owner review still required")
    except b.InvalidIPA as exc:
        return dict(data, status="rejected", reason=str(exc)[:180])
    except Exception as exc:
        # Do not emit arbitrary URLs, credentials or response content from exceptions.
        return dict(data, status="pending", reason=type(exc).__name__)


def safe_int(x):
    return x if type(x) is int and x >= 0 else 0


def rank(meta, evidence, ago=0):
    # A modest independent ranking for triage, not quality or safety: popularity, activity, source corroboration and growth.
    stars = safe_int(meta.get("stargazers_count")); growth = max(0, safe_int(ago))
    try:
        days = max(0, (datetime.now(timezone.utc) - datetime.fromisoformat(meta["pushed_at"].replace("Z", "+00:00"))).days)
    except (ValueError, TypeError, KeyError, AttributeError):
        days = 365
    return round(35 * min(1, math.log10(stars + 1) / 4) + 35 / (1 + days / 45)
                 + 20 * min(1, math.log10(growth + 1) / 2.5) + 10 * min(1, len(evidence) / 3), 2)


def discover(limit, previous, *, api=b.gh_json, read_feed=feed_json):
    catalog = json.loads((ROOT / "apps.json").read_text())
    known = {r for a in catalog["apps"] if (r := repo_key(b.repo_of(a)))}
    known.update(r for c in b.APPS if (r := repo_key(c.get("repo"))))
    bundles = {a["bundleIdentifier"].casefold() for a in catalog["apps"]}
    leads = defaultdict(set); metadata = {}; explicit = []; errors = []; source_stats = {}
    for source, url in SOURCES.items():
        try:
            data = read_feed(url); rows = source_rows(source, data)
            source_stats[source] = {"apps": len(data["apps"]), "recognized": len(rows), "status": "ok", "url": url}
            for row in rows:
                if source != "altgallery": explicit.append(row)
                if row["host"] == "github.com": leads[row["repo"].casefold()].add(source)
        except Exception as exc:
            source_stats[source] = {"status": "pending", "url": url, "reason": type(exc).__name__}
    for query in QUERIES:
        try:
            response = api("https://api.github.com/search/repositories?" + u.urlencode({"q": query, "sort": "updated", "order": "desc", "per_page": 25}), timeout=18)
            if not isinstance(response.get("items"), list): raise ValueError("invalid search")
            if response.get("incomplete_results"): errors.append({"query": query, "reason": "incomplete_results"})
            for m in response["items"]:
                key = repo_key(m.get("full_name"))
                if key and not m.get("archived") and not m.get("disabled") and not m.get("private"):
                    leads[key].add("github-search"); metadata[key] = m
        except Exception as exc:
            errors.append({"query": query, "reason": type(exc).__name__})
    today = datetime.now(timezone.utc).date().isoformat(); cutoff = (datetime.now(timezone.utc).date() - timedelta(days=14)).isoformat()
    prior_history = previous.get("history", {})
    history = {day: rows for day, rows in prior_history.items() if cutoff <= day <= today and isinstance(rows, dict)} if isinstance(prior_history, dict) else {}
    last = previous.get("reviewed", {}) if isinstance(previous.get("reviewed", {}), dict) else {}
    def delta(k, m):
        target = (datetime.now(timezone.utc).date() - timedelta(days=7)).isoformat()
        old = history.get(target, {}).get(k)
        return max(0, safe_int(m.get("stargazers_count")) - old) if type(old) is int else 0
    ordered = sorted((k for k in leads if k not in known and not any(row["repo"].casefold()==k for row in explicit)),
                     key=lambda k:(last.get(k, ""), -rank(metadata.get(k, {}), leads[k], delta(k, metadata.get(k, {}))), k))
    rows = []; budget = [TOTAL_FULL]; checked = dict(last)
    def git_release(key):
        return api(f"https://api.github.com/repos/{key}/releases?per_page=20", timeout=18)
    seen_explicit = set()
    for row in explicit:
        if (row["source"], row["url"]) in seen_explicit: continue
        seen_explicit.add((row["source"], row["url"]))
        key = row["repo"].casefold()
        if key in known or str(row.get("declaredBundle") or "").casefold() in bundles:
            rows.append(dict(row, status="already_catalogued")); continue
        try:
            if row["host"] == "github.com":
                rels = git_release(key)
                asset = next((a for rel in rels if not rel.get("draft") and rel.get("tag_name") == row["tag"]
                              for a in rel.get("assets", []) if available_asset(key,a) and a["browser_download_url"] == row["url"]), None)
                if not asset:
                    rows.append(dict(row, status="pending", reason="declared asset not in recent official releases")); continue
                row.update(size=asset["size"], digest=asset.get("digest"), assetID=asset.get("id"))
            elif row["host"] == "raw.githubusercontent.com":
                row = pin_author_raw(row, api)
            else:
                # Explicit author-hosted source. Keep separately from GitHub release-proven candidates.
                row.update(size=row.get("declaredSize"), digest=row.get("declaredDigest"), provenance="author_feed_only")
            rows.append(review(row,budget,bundles))
        except Exception as exc:
            rows.append(dict(row,status="pending",reason=type(exc).__name__))
    for key in ordered[:limit]:
        try:
            m = metadata.get(key) or api(f"https://api.github.com/repos/{key}", timeout=18)
            metadata[key] = m
            if m.get("archived") or m.get("disabled") or m.get("private") or repo_key(m.get("full_name")) != key:
                rows.append({"repo": key, "status": "excluded", "reason": "archived, disabled, private or renamed"}); continue
            releases = git_release(key)
            picks = release_candidates(key,releases)
            if not picks:
                rows.append({"repo":key,"status":"no_ipa","evidence":sorted(leads[key])}); continue
            for rel,a,count in picks:
                row = {"repo":key,"tag":rel["tag_name"],"url":a["browser_download_url"],"name":a["name"],
                       "size":a["size"],"digest":a.get("digest"),"assetID":a.get("id"),"assetCount":count,
                       "prerelease":bool(rel.get("prerelease")),"publishedAt":rel["published_at"],
                       "license":(m.get("license") or {}).get("spdx_id"),"stars":safe_int(m.get("stargazers_count")),
                       "score":rank(m,leads[key],delta(key,m)),"evidence":sorted(leads[key])}
                rows.append(review(row,budget,bundles))
        except Exception as exc:
            rows.append({"repo":key,"status":"pending","reason":type(exc).__name__})
        finally:
            checked[key]=today
    history[today]={**history.get(today,{}),**{k:safe_int(m.get("stargazers_count")) for k,m in metadata.items()}}
    by_bundle=defaultdict(set)
    for row in rows:
        if row.get("bundleIdentifier"): by_bundle[row["bundleIdentifier"].casefold()].add(row.get("repo"))
    for row in rows:
        if row.get("bundleIdentifier") and len(by_bundle[row["bundleIdentifier"].casefold()])>1 and row["status"] in {"metadata_verified","digest_verified","blob_verified"}:
            row["status"]="bundle_conflict"; row["reason"]="multiple candidate repositories"
    return {"schema":1,"checkedAt":datetime.now(timezone.utc).isoformat(),"sources":source_stats,"searchErrors":errors,
            "candidateRepos":len(ordered),"reviewedRepos":min(limit,len(ordered)),"results":rows,
            "candidateQueue":[{"repo":k,"evidence":sorted(leads[k]),"lastReviewed":checked.get(k)}
                              for k in ordered],
            "history":history,"reviewed":{k:v for k,v in checked.items() if isinstance(v,str) and v>=cutoff}}


def summary(report):
    from collections import Counter
    counts=Counter(r["status"] for r in report["results"])
    lines=["# IPA 发现雷达（仅候选，不进入订阅）", "", f"检查时间：{report['checkedAt']}",
           "", "状态："+" / ".join(f"{k}: {v}" for k,v in sorted(counts.items())), "", "## 源状态"]
    for name,s in report["sources"].items(): lines.append(f"- {name}: {s['status']}；识别 {s.get('recognized',0)} 条")
    lines += ["", f"GitHub 候选 {report['candidateRepos']} 个仓库；本轮检查 {report['reviewedRepos']} 个；搜索异常 {len(report['searchErrors'])}。", "", "## 待审候选"]
    def display(value):
        # The report is public Markdown, never interpret arbitrary plist text as markup.
        return re.sub(r"[^A-Za-z0-9_.+ -]", "?", str(value or ""))[:100]
    for r in report["results"]:
        if r["status"] in {"already_catalogued","no_ipa","excluded"}:continue
        repo=r.get("repo", "")
        if repo_key(repo):lines.append(f"- `{repo}` · {r['status']}" + (f" · `{display(r.get('bundleIdentifier'))}` {display(r.get('version'))} / {display(r.get('buildVersion'))}" if r.get("bundleIdentifier") else ""))
    lines += ["", "说明：元数据及摘要校验不等于安全、签名或真机安装证明。候选需经过既有收录门禁。"]
    return "\n".join(lines)+"\n"


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--limit",type=int,default=12);p.add_argument("--previous",type=Path);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    if not 0<=a.limit<=30:p.error("limit must be 0..30")
    previous={}
    if a.previous and a.previous.is_file():
        try:
            if a.previous.stat().st_size>MAX_FEED:raise ValueError("oversized prior report")
            previous=json.loads(a.previous.read_text()); assert isinstance(previous,dict)
        except (OSError,ValueError,AssertionError): previous={}
    report=discover(a.limit,previous);a.out.mkdir(parents=True,exist_ok=True)
    (a.out/"radar.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    (a.out/"radar.md").write_text(summary(report));print(summary(report))
    if not any(s["status"]=="ok" for s in report["sources"].values()) and len(report["searchErrors"])==len(QUERIES):return 1
    return 0


if __name__=="__main__":raise SystemExit(main())
