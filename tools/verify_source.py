#!/usr/bin/env python3
"""Validate every client representation before publishing apps.json."""
import argparse
import datetime
import json
import os
import re
import sys
import urllib.parse

TRACKS = {"stable", "alpha", "nightly", "local", "unknown"}
CRITICAL = ("version", "date", "downloadURL", "size", "minOSVersion", "buildVersion",
            "buildNumber", "releaseTag", "source", "publishedAt", "buildDate", "prerelease", "assetDigest", "assetID", "assetUploadedAt", "releasePublishedAt")


def text(value):
    return isinstance(value, str) and bool(value.strip())


def https(value):
    if not text(value) or any(c.isspace() or ord(c) < 32 for c in value):
        return False
    try:
        u = urllib.parse.urlsplit(value)
        return (u.scheme == "https" and bool(u.hostname) and u.username is None
                and u.password is None and u.port in (None, 443)
                and bool(re.fullmatch(r"[A-Za-z0-9.-]+", u.hostname))
                and not u.hostname.startswith(".") and ".." not in u.hostname)
    except ValueError:
        return False


def identity(v):
    return v.get("assetDigest") or tuple(v.get(k) for k in ("version", "buildVersion", "downloadURL", "releaseTag", "date"))


def client_version_id(v):
    # Classic's versionID excludes asset identity and minimum OS.
    build = v.get("buildVersion")
    return f"{v.get('version')}|{'nil' if build is None else build}"


def fingerprint(v):
    return json.dumps({k: v.get(k) for k in CRITICAL}, sort_keys=True)


def validate(src, min_apps=1):
    errors = []
    def fail(where, message):
        errors.append("%s: %s" % (where, message))

    def release(v, where):
        if not isinstance(v, dict):
            fail(where, "release must be an object")
            return False
        for k in ("version", "date", "downloadURL", "minOSVersion"):
            if not text(v.get(k)):
                fail(where, "%s must be a nonempty string" % k)
        if not https(v.get("downloadURL")):
            fail(where, "downloadURL must have a valid HTTPS host")
        if type(v.get("size")) is not int or v["size"] <= 0:
            fail(where, "size must be a positive integer")
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v.get("date", ""))):
                raise ValueError()
            datetime.date.fromisoformat(v["date"])
        except (ValueError, TypeError):
            fail(where, "invalid calendar date")
        if "buildDate" in v:
            try:
                if datetime.date.fromisoformat(v["buildDate"]).isoformat() != v["buildDate"]:
                    raise ValueError()
            except (ValueError, TypeError):
                fail(where, "invalid build date")
        if "publishedAt" in v:
            try:
                stamp = datetime.datetime.fromisoformat(v["publishedAt"].replace("Z", "+00:00"))
                if stamp.tzinfo is None or stamp.date().isoformat() != v.get("date"):
                    raise ValueError()
            except (ValueError, TypeError, AttributeError):
                fail(where, "publishedAt must be a timezone-aware timestamp matching date")
        for k in ("buildVersion", "buildNumber", "releaseTag", "source"):
            if k in v and not text(v[k]):
                fail(where, "%s must be a nonempty string" % k)
        if "source" in v and not https(v["source"]):
            fail(where, "invalid source URL")
        if "prerelease" in v and type(v["prerelease"]) is not bool:
            fail(where, "prerelease must be boolean")
        if "assetDigest" in v and not re.fullmatch(r"sha256:[a-f0-9]{64}", str(v["assetDigest"])):
            fail(where, "invalid asset digest")
        if "buildNumber" in v and v["buildNumber"] != v.get("buildVersion"):
            fail(where, "buildNumber differs from buildVersion")
        return True

    if not isinstance(src, dict):
        return ["source must be an object"]
    for k in ("name", "identifier"):
        if not text(src.get(k)):
            fail("source", "%s must be a nonempty string" % k)
    apps = src.get("apps")
    if not isinstance(apps, list):
        return errors + ["apps must be an array"]
    if len(apps) < min_apps:
        fail("source", "too few apps: %d < %d" % (len(apps), min_apps))
    seen = set()
    for index, a in enumerate(apps):
        where = "app[%d]" % index
        if not isinstance(a, dict):
            fail(where, "must be an object")
            continue
        for k in ("name", "bundleIdentifier", "developerName", "localizedDescription", "iconURL", "tintColor", "category"):
            if not text(a.get(k)):
                fail(where, "%s must be a nonempty string" % k)
        if not https(a.get("iconURL")):
            fail(where, "invalid iconURL")
        bid = a.get("bundleIdentifier")
        if text(bid):
            key = bid.casefold()
            if key in seen:
                fail(where, "duplicate bundleIdentifier")
            seen.add(key)
        chans, flat = a.get("releaseChannels"), a.get("versions")
        if not isinstance(chans, list) or not chans or not isinstance(flat, list) or not flat:
            fail(where, "releaseChannels and versions must be nonempty arrays")
            continue
        tracks, all_releases, beta = [], [], []
        for c in chans:
            if not isinstance(c, dict):
                fail(where, "channel must be an object")
                continue
            track = c.get("track")
            if not isinstance(track, str) or track not in TRACKS:
                fail(where, "invalid track")
            tracks.append(str(track))
            rels = c.get("releases")
            if not isinstance(rels, list) or not rels:
                fail(where, "channel releases must be a nonempty array")
                continue
            valid = [v for v in rels if release(v, where)]
            if len({fingerprint(v) for v in valid}) != len(valid):
                fail(where, "duplicate channel release")
            if len({client_version_id(v) for v in valid}) != len(valid):
                fail(where, "duplicate channel version/build identity")
            all_releases.extend(valid)
            if track != "stable":
                beta.extend(valid)
        if len(set(tracks)) != len(tracks) or tracks.count("stable") != 1:
            fail(where, "tracks must be unique with exactly one stable")
        valid_flat = [v for v in flat if release(v, where)]
        if {fingerprint(v) for v in valid_flat} != {fingerprint(v) for v in all_releases}:
            fail(where, "flat/channel critical release payload mismatch")
        # JSON identities are safe even when malformed scalar values are containers.
        keys = [json.dumps(identity(v), sort_keys=True) for v in valid_flat]
        if len(keys) != len(set(keys)):
            fail(where, "duplicate flat release identity")
        if len({client_version_id(v) for v in valid_flat}) != len(valid_flat):
            fail(where, "duplicate flat version/build identity")
        if not errors:
            from build_source import sort_versions
            if valid_flat != sort_versions(valid_flat):
                fail(where, "versions are not ordered by version/build evidence")
        if "beta" in a and type(a["beta"]) is not bool:
            fail(where, "beta must be boolean")
        if valid_flat:
            expected = valid_flat[0].get("prerelease", any(identity(valid_flat[0]) == identity(v) for v in beta))
            if bool(a.get("beta", False)) != expected:
                fail(where, "beta badge does not match first release identity")
        stable = next((c.get("releases") for c in chans if isinstance(c, dict) and c.get("track") == "stable"), [])
        if stable and isinstance(stable[0], dict):
            if valid_flat and "prerelease" in valid_flat[0] and (
                    fingerprint(stable[0]) != fingerprint(valid_flat[0])
                    or any(c.get("releases") != stable for c in chans if c.get("track") in {"alpha", "nightly"})):
                fail(where, "default, Beta and flat versions must agree")
            mapping = {"version": "version", "versionDate": "date", "downloadURL": "downloadURL",
                       "size": "size", "minOSVersion": "minOSVersion"}
            for old, new in mapping.items():
                if old in a and a[old] != stable[0].get(new):
                    fail(where, "legacy %s differs from stable head" % old)
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default=os.path.join(os.path.dirname(__file__), "..", "apps.json"))
    parser.add_argument("--min-apps", default="1",
                        help="最少应用数；传 auto 时直接取 build_source.APPS 的长度")
    args = parser.parse_args()
    if args.min_apps == "auto":
        # 门禁跟着配置走：加/删一个应用不用再改 workflow 里的硬编码数字。
        # 仍然取「等于配置数」，少一个就整轮中止，不会把缩水的源推给用户。
        from build_source import APPS
        expected = len(APPS)
        print("自动门禁：APPS=%d 个应用" % expected)
    else:
        expected = int(args.min_apps)
    try:
        with open(args.file, encoding="utf-8") as stream:
            errors = validate(json.load(stream), expected)
    except (OSError, ValueError) as exc:
        errors = [str(exc)]
    for error in errors:
        print("✗ " + error, file=sys.stderr)
    if not errors:
        print("✓ Source schema, identity and client payload validation passed")
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
