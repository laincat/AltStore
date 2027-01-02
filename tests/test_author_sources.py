"""Dedicated first-party author adapters; no real network or credentials."""
import io
import json
import hashlib
import plistlib
import zipfile
import tempfile
import unittest
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import build_source as b


class AuthorSourcesTests(unittest.TestCase):
    def setUp(self):
        self.lemon = next(c for c in b.APPS if c.get("authorFeed") == b.LEMONX_FEED)
        self.box = next(c for c in b.APPS if c.get("authorFeed") == b.MIKEBUILDS_FEED)

    def feed(self, cfg, version, build="465"):
        is_lemon = cfg is self.lemon
        url = (f"https://codeberg.org/ltchipotle/LemoNX.Binaries/releases/download/{version}-{build}/LemoNX-{version}-{build}.ipa"
               if is_lemon else f"https://raw.githubusercontent.com/mikevillarroel/mikebuilds-source/main/releases/BuildBox-{version}.ipa")
        row = {"version": version, "date": "2026-12-30", "downloadURL": url,
               "minOSVersion": "17.0" if is_lemon else "18.0", "size": 100}
        if is_lemon:
            row.update(buildVersion=build, sha256="a"*64)
        return {"apps": [{"bundleIdentifier": cfg["bundleIdentifier"], "versions": [row]}]}

    def meta(self, cfg, version, build="465"):
        return dict(bundleIdentifier=cfg["bundleIdentifier"], version=version, buildVersion=build,
                    size=100, minOSVersion="17.0" if cfg is self.lemon else "18.0", displayName=cfg["name"])

    def test_lemonx_exact_path_and_digest(self):
        data = self.feed(self.lemon,"2026.12.30")
        with patch.object(b,"fetch",return_value=(json.dumps(data).encode(),{})), patch.object(
                b,"verified_author_payload",return_value=(self.meta(self.lemon,"2026.12.30"),"a"*64)) as verify:
            rel, = b.author_releases(self.lemon,{})
            self.assertEqual(rel["source"],b.LEMONX_FEED)
            self.assertEqual(rel["tag_name"],"2026.12.30-465")
            self.assertEqual(verify.call_args.kwargs["digest"],"a"*64)
        data["apps"][0]["versions"][0]["downloadURL"]="https://invalid.example/app.ipa"
        with patch.object(b,"fetch",return_value=(json.dumps(data).encode(),{})):
            with self.assertRaises(b.InvalidIPA):
                b.author_releases(self.lemon,{})

    def test_buildbox_pins_blob_and_checks_real_metadata(self):
        data = self.feed(self.box,"2.3.0")
        def api(url):
            if "/branches/" in url:return {"commit":{"sha":"b"*40,"commit":{"tree":{"sha":"c"*40}}}}
            return {"tree":[{"path":"releases/BuildBox-2.3.0.ipa","type":"blob","mode":"100644","size":100,"sha":"d"*40}]}
        with patch.object(b,"fetch",return_value=(json.dumps(data).encode(),{})), patch.object(b,"gh_json",side_effect=api), patch.object(
                b,"verified_author_payload",return_value=(self.meta(self.box,"2.3.0","487"),"a"*64)) as verify:
            rel, = b.author_releases(self.box,{})
            asset, = rel["assets"]
            self.assertIn("/"+"b"*40+"/",asset["browser_download_url"])
            self.assertEqual(verify.call_args.kwargs["blob"],"d"*40)
            self.assertEqual(rel["tag_name"],"git-"+"b"*40)
            self.assertEqual(asset["digest"],"sha256:"+"a"*64)
            verify.return_value=(self.meta(self.box,"2.2.0","487"),"a"*64)
            with self.assertRaises(b.InvalidIPA):
                b.author_releases(self.box,{})

    def test_buildbox_direct_release_requires_current_asset_digest(self):
        data = self.feed(self.box, "2.3.0")
        row = data["apps"][0]["versions"][0]
        row["downloadURL"] = "https://github.com/mikevillarroel/buildbox-ios/releases/download/v2.3.0/BuildBox-2.3.0.ipa"
        release = {"tag_name": "v2.3.0", "draft": False, "assets": [
            {"name": "BuildBox-2.3.0.ipa", "browser_download_url": row["downloadURL"],
             "state": "uploaded", "digest": "sha256:" + "a"*64, "size": 100}]}
        with patch.object(b, "fetch", return_value=(json.dumps(data).encode(), {})), patch.object(
                b, "gh_json", return_value=release), patch.object(b, "verified_author_payload",
                return_value=(self.meta(self.box, "2.3.0", "487"), "a"*64)) as verify:
            rel, = b.author_releases(self.box, {})
            self.assertEqual(rel["tag_name"], "v2.3.0")
            self.assertEqual(verify.call_args.kwargs["digest"], "a"*64)
            release["assets"][0]["digest"] = None
            with self.assertRaises(b.InvalidIPA):
                b.author_releases(self.box, {})

    def test_full_archive_hash_and_pinned_cache(self):
        f=io.BytesIO()
        with zipfile.ZipFile(f,"w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("Payload/Test.app/Info.plist",plistlib.dumps({
                "CFBundleIdentifier":"test.app","CFBundleShortVersionString":"1.0",
                "CFBundleVersion":"1","MinimumOSVersion":"17.0","CFBundleSupportedPlatforms":["iPhoneOS"]}))
        raw=f.getvalue()
        digest=hashlib.sha256(raw).hexdigest()
        blob=hashlib.sha1(f"blob {len(raw)}\0".encode()+raw,usedforsecurity=False).hexdigest()
        class Response(io.BytesIO):
            status=200
            headers={}
        with tempfile.TemporaryDirectory() as directory, patch.object(b,"CACHE_DIR",directory), patch.object(
                b,"open_url",side_effect=lambda *a,**kw:Response(raw)) as request:
            url="https://raw.githubusercontent.com/example/repo/pin/Test.ipa"
            info, actual=b.verified_author_payload(url,len(raw),blob=blob)
            self.assertEqual(info["bundleIdentifier"],"test.app")
            self.assertEqual(actual,digest)
            self.assertEqual(b.verified_author_payload(url,len(raw),blob=blob),(info,actual))
            self.assertEqual(request.call_count,1)
            with self.assertRaises(b.InvalidIPA):
                b.verified_author_payload(url,len(raw),blob="f"*40)
            with self.assertRaises(b.InvalidIPA):
                b.verified_author_payload(url,len(raw),digest="f"*64)

    def test_author_good_then_transient_or_bad_new_asset_preserves_previous(self):
        for cfg, label, next_label in [(self.lemon,"2026.12.30","2027.01.02"),(self.box,"2.3.0","2.4.0")]:
            with self.subTest(repo=cfg["repo"]), tempfile.TemporaryDirectory() as directory:
                path=Path(directory)/"apps.json"
                feed=self.feed(cfg,label)
                def pin(name,size):
                    return f"https://raw.githubusercontent.com/mikevillarroel/mikebuilds-source/{'b'*40}/releases/{name}","b"*40,"c"*40
                with patch.object(b,"APPS",[cfg]), patch.object(b,"icon_url_ok",return_value=True), patch.object(b,"fetch",return_value=(json.dumps(feed).encode(),{})) as fetch, patch.object(b,"pin_buildbox_release",side_effect=pin), patch.object(
                        b,"verified_author_payload",return_value=(self.meta(cfg,label),"a"*64)) as verified:
                    good,_=b.build(prev_path=str(path))
                    path.write_text(json.dumps(good))
                    self.assertEqual(b.repo_of(good["apps"][0]),cfg["repo"])
                    self.assertEqual(good["apps"][0]["versions"][0]["assetDigest"],"sha256:"+"a"*64)
                    fetch.side_effect=URLError("temporary outage")
                    stale,carried=b.build(prev_path=str(path))
                    self.assertEqual(stale["apps"],good["apps"])
                    self.assertEqual(carried,[cfg["name"]])
                    fetch.side_effect=None
                    fetch.return_value=(json.dumps(self.feed(cfg,next_label)).encode(),{})
                    verified.side_effect=b.InvalidIPA("different bytes")
                    stale,_=b.build(prev_path=str(path))
                    self.assertEqual(stale["apps"],good["apps"])
                    if cfg is self.lemon:
                        fetch.return_value=(json.dumps(feed).encode(),{})
                        with self.assertRaises(ValueError):
                            b.build(prev_path=str(path))


if __name__=="__main__":
    unittest.main()
