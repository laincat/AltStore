"""Offline adversarial regression fixtures. No live credentials or requests."""
import copy
from email.message import Message
import hashlib
import io
import json
import os
from pathlib import Path
import plistlib
import ssl
import struct
import sys
import tempfile
import unittest
from unittest.mock import call, patch, Mock
import urllib.error
import urllib.request
import zipfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import build_source as b
import verify_source as v
import publish_cnb_release as cnb


class Response(io.BytesIO):
    def __init__(self, body, status=206, **headers):
        super().__init__(body)
        self.status = status
        self.headers = Message()
        for k, value in headers.items():
            self.headers[k.replace('_', '-')] = value


class NetworkTests(unittest.TestCase):
    def test_tls_default_unchanged(self):
        ctx = ssl._create_default_https_context()
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(ctx.check_hostname)

    def test_token_only_github_api(self):
        for url in ['https://gh-proxy.com/https://api.github.com/x', 'http://api.github.com/x',
                    'https://api.github.com.evil/x', 'https://user@api.github.com/x',
                    'https://api.github.com:444/x']:
            with self.subTest(url=url), patch.dict(os.environ, {'GITHUB_TOKEN': 'DUMMY'}), patch.object(b, 'open_url') as opened:
                with self.assertRaises(ValueError):
                    b.gh_json(url)
                opened.assert_not_called()

    def test_api_no_proxy_on_failure(self):
        with patch.dict(os.environ, {'GITHUB_TOKEN': 'DUMMY'}), patch.object(b, 'open_url', side_effect=OSError('offline')) as opened:
            with self.assertRaises(OSError):
                b.gh_json('https://api.github.com/repos/example/example/releases')
            self.assertEqual(opened.call_count, 1)
            self.assertEqual(opened.call_args.args[0].get_header('Authorization'), 'Bearer DUMMY')

    def test_authenticated_redirects_refused(self):
        req = urllib.request.Request('https://api.github.com/x', headers={'Authorization': 'Bearer DUMMY'})
        for url in ['https://api.github.com/y', 'https://evil.example/y', 'http://api.github.com/y']:
            with self.subTest(url=url), self.assertRaises(ValueError):
                b.SafeRedirect().redirect_request(req, None, 302, 'found', {}, url)

    def test_unsigned_redirect_strips_cookie(self):
        req = urllib.request.Request('https://github.com/x', headers={'Cookie': 'dummy'})
        new = b.SafeRedirect().redirect_request(req, None, 302, 'found', {}, 'https://release-assets.githubusercontent.com/y')
        self.assertFalse(new.has_header('Cookie'))

    def test_range_success(self):
        with patch.object(b, 'open_url', return_value=Response(b'abc', Content_Range='bytes 2-4/10')):
            self.assertEqual(b.fetch_ranged('https://github.com/a', 2, 4), b'abc')

    def test_probe_falls_back_to_the_api_asset_when_download_route_fails(self):
        # 2026-11-09 实测：releases/download 整段 504，同一时刻 API 资源端点仍能
        # 302 到可用 CDN。兜底必须只在瞬时故障时启用，且只解析一次签名地址。
        calls = []
        def resolve(api_url):
            calls.append(api_url)
            return 'https://release-assets.githubusercontent.com/x'
        gate = urllib.error.HTTPError('https://github.com/x', 504, 'gateway timeout', None, None)
        tried = []
        def fake_ranged(url, start, end):
            tried.append(url)
            if url.startswith('https://github.com/'):
                raise gate
            return b'ok'
        source = b._ProbeTransport('https://github.com/x', 'https://api.github.com/repos/o/r/releases/assets/1', resolve=resolve)
        with patch.object(b, 'remote_total', side_effect=gate),              patch.object(b, 'fetch_ranged', side_effect=fake_ranged):
            self.assertEqual(source.ranged(0, 1), b'ok')
            self.assertEqual(source.ranged(2, 3), b'ok')
        self.assertEqual(len(calls), 1)
        self.assertEqual(tried[-1], 'https://release-assets.githubusercontent.com/x')

    def test_probe_does_not_fall_back_on_contract_errors(self):
        def resolve(api_url):
            raise AssertionError('must not resolve')
        source = b._ProbeTransport('https://github.com/x', 'https://api.github.com/repos/o/r/releases/assets/1', resolve=resolve)
        with patch.object(b, 'fetch_ranged', side_effect=ValueError('Server did not honor byte range')):
            with self.assertRaises(ValueError):
                source.ranged(0, 1)

    def test_probe_without_api_url_keeps_failing(self):
        gate = urllib.error.HTTPError('https://github.com/x', 504, 'gateway timeout', None, None)
        source = b._ProbeTransport('https://github.com/x')
        with patch.object(b, 'remote_total', side_effect=gate):
            with self.assertRaises(urllib.error.HTTPError):
                source.total()

    def test_signed_asset_url_rejects_non_api_hosts(self):
        with self.assertRaises(ValueError):
            b.signed_asset_url('https://example.test/releases/assets/1')

    def test_transient_failures_are_retried(self):
        # 2026-11-09 实测：Release 资源刚上传后部分边缘节点返回 504，
        # 探测失败会让该应用退回上一次的数据。重试必须能吃掉这种抖动。
        calls = []
        def flaky():
            calls.append(1)
            if len(calls) < 3:
                raise urllib.error.HTTPError('https://github.com/x', 504, 'gateway timeout', None, None)
            return b'ok'
        slept = []
        self.assertEqual(b.retry_transient(flaky, sleep=slept.append), b'ok')
        self.assertEqual(len(calls), 3)
        self.assertEqual(slept, [5, 15])

    def test_contract_failures_are_not_retried(self):
        calls = []
        def broken():
            calls.append(1)
            raise ValueError('Server did not honor byte range')
        with self.assertRaises(ValueError):
            b.retry_transient(broken, sleep=lambda _s: None)
        self.assertEqual(len(calls), 1)

    def test_retries_give_up_and_raise_the_last_error(self):
        calls = []
        def always():
            calls.append(1)
            raise urllib.error.HTTPError('https://github.com/x', 503, 'unavailable', None, None)
        with self.assertRaises(urllib.error.HTTPError):
            b.retry_transient(always, attempts=3, sleep=lambda _s: None)
        self.assertEqual(len(calls), 3)

    def test_range_retries_an_interrupted_body(self):
        short = Response(b'ab', Content_Range='bytes 2-4/10')
        full = Response(b'abc', Content_Range='bytes 2-4/10')
        with patch.object(b, 'open_url', side_effect=[short, full]):
            data = b.retry_transient(lambda: b.fetch('https://github.com/a', 2, 4)[0], delays=())
        self.assertEqual(data, b'abc')

    def test_range_rejects_wrong_status_bounds_and_body(self):
        responses = [Response(b'abc', status=200, Content_Range='bytes 2-4/10'),
                     Response(b'abc', Content_Range='bytes 0-2/10'),
                     Response(b'abc', Content_Range='bytes 2-4/*'),
                     Response(b'abc', Content_Range='bytes 2-4/4'),
                     Response(b'abcd', Content_Range='bytes 2-4/10'),
                     Response(b'abc', Content_Range='bytes 2-4/10', Content_Encoding='gzip'),
                     Response(b'abc', Content_Range=f'bytes 2-4/{b.MAX_IPA+1}')]
        for response in responses:
            with self.subTest(response=response.headers), patch.object(b, 'open_url', return_value=response), self.assertRaises(ValueError):
                b.fetch('https://github.com/a', 2, 4)

    def test_range_request_bound(self):
        with patch.object(b, 'open_url') as opened:
            for start, end in [(-1, 1), (2, 1), (0, b.MAX_RESPONSE), (b.MAX_IPA, b.MAX_IPA)]:
                with self.assertRaises(ValueError):
                    b.fetch('https://github.com/a', start, end)
            opened.assert_not_called()

    def test_json_size_bound(self):
        with patch.object(b, 'MAX_RESPONSE', 3), patch.object(b, 'open_url', return_value=Response(b'[12345]', status=200)), self.assertRaises(ValueError):
            b.gh_json('https://api.github.com/x')

    def test_cnb_host_and_redirect_boundary(self):
        for url in ['http://api.cnb.cool/x', 'https://other.example/x', 'https://x@api.cnb.cool/x']:
            with self.assertRaises(ValueError):
                cnb._api('POST', url, 'DUMMY')
        with self.assertRaises(ValueError):
            cnb.NoAuthRedirect().redirect_request(None, None, 302, '', {}, 'https://evil.example')

    def test_cnb_upload_no_http(self):
        with tempfile.NamedTemporaryFile() as f, self.assertRaises(ValueError):
            cnb._put_file('http://example.com/upload', f.name)


class ArchiveTests(unittest.TestCase):
    def archive(self, compression=zipfile.ZIP_DEFLATED, value=None):
        out = io.BytesIO()
        value = value if value is not None else {'CFBundleIdentifier': 'test.app', 'CFBundleShortVersionString': '1.0',
                     'CFBundleVersion': '1', 'MinimumOSVersion': '15.0'}
        with zipfile.ZipFile(out, 'w', compression=compression) as z:
            z.writestr('Payload/Test.app/Info.plist', plistlib.dumps(value))
        return out.getvalue()

    def probe(self, data):
        with patch.object(b, 'remote_total', return_value=len(data)), patch.object(b, 'fetch_ranged', side_effect=lambda url,start,end: data[start:end+1]):
            return b.probe_ipa('https://github.com/a')

    def test_real_zip_stored_and_deflate(self):
        for method in [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED]:
            self.assertEqual(self.probe(self.archive(method))['bundleIdentifier'], 'test.app')

    def test_watch_in_main_app_name_and_nested_watch_plist(self):
        plist = {'CFBundleIdentifier': 'test.app', 'CFBundleShortVersionString': '1.0',
                 'CFBundleVersion': '1', 'MinimumOSVersion': '15.0'}
        paths = ['Payload/IPA Watch.app/Watch/Companion.app/Info.plist', 'Payload/IPA Watch.app/Info.plist']
        for extra in ([], ['Payload/Second.app/Info.plist']):
            with self.subTest(extra=extra):
                out = io.BytesIO()
                with zipfile.ZipFile(out, 'w') as archive:
                    archive.writestr(paths[0], plistlib.dumps(dict(plist, DTPlatformName='watchos')))
                    for path in paths[1:] + extra:
                        archive.writestr(path, plistlib.dumps(dict(plist, DTPlatformName='iphoneos')))
                if extra:
                    with self.assertRaisesRegex(b.InvalidIPA, 'multiple top-level apps'):
                        self.probe(out.getvalue())
                else:
                    self.assertEqual(self.probe(out.getvalue())['bundleIdentifier'], 'test.app')

    def test_one_uses_verified_archive_when_origin_ignores_ranges(self):
        cfg = next(app for app in b.APPS if app['name'] == 'One')
        ipa = self.archive(value={'CFBundleIdentifier': cfg['bundleIdentifier'],
                                  'CFBundleShortVersionString': '2.2.0',
                                  'CFBundleVersion': '30', 'MinimumOSVersion': '15.0'})
        url = 'https://yu9191.pages.dev/releases/2.2.0-30/One-unsigned.ipa'
        version = {'version': '2.2.0', 'buildVersion': '30', 'date': '2026-12-15T07:47:13Z',
                   'downloadURL': url, 'size': len(ipa), 'sha256': hashlib.sha256(ipa).hexdigest()}
        feed = {'apps': [{'bundleIdentifier': cfg['bundleIdentifier'], 'versions': [version]}]}
        with patch.object(b, 'fetch', side_effect=[(json.dumps(feed).encode(), {}), (ipa, {})]), \
                patch.object(b, 'probe_cached', side_effect=AssertionError('unexpected range probe')):
            picks = b.collect(b.one_releases(cfg), cfg)
            releases, bundle, failed = b.make_versions(picks, cfg['repo'], cfg['bundleIdentifier'])
        release, = releases
        self.assertEqual(bundle, cfg['bundleIdentifier'])
        self.assertFalse(failed)
        self.assertEqual(release['source'], cfg['altSourceURL'])
        self.assertEqual(release['downloadURL'], url)
        version['sha256'] = '0' * 64
        with patch.object(b, 'fetch', side_effect=[(json.dumps(feed).encode(), {}), (ipa, {})]), \
                self.assertRaisesRegex(ValueError, 'checksum'):
            b.one_releases(cfg)

    def test_one_revalidates_a_strong_etag_and_rechecks_changed_bytes(self):
        cfg = next(app for app in b.APPS if app['name'] == 'One')
        bundle = cfg['bundleIdentifier']
        ipa = self.archive(value={'CFBundleIdentifier': bundle, 'CFBundleShortVersionString': '2.2.0',
                                  'CFBundleVersion': '30', 'MinimumOSVersion': '15.0'})
        url = 'https://yu9191.pages.dev/releases/2.2.0-30/One-unsigned.ipa'
        version = {'version': '2.2.0', 'buildVersion': '30', 'size': len(ipa),
                   'sha256': hashlib.sha256(ipa).hexdigest()}
        tag = '"verified"'
        not_modified = urllib.error.HTTPError(url, 304, 'Not Modified', {'ETag': tag}, io.BytesIO())
        responses = [(ipa, {'ETag': tag}), not_modified, (b'changed', {'ETag': '"new"'}), (ipa, {'ETag': tag})]
        with (tempfile.TemporaryDirectory() as directory, patch.object(b, 'CACHE_DIR', directory),
              patch.object(b, 'fetch', side_effect=responses) as download):
            checked = b.verify_one_ipa(url, version, bundle, False)
            self.assertEqual(b.verify_one_ipa(url, version, bundle, False), checked)
            with self.assertRaisesRegex(b.InvalidIPA, 'checksum or size'):
                b.verify_one_ipa(url, version, bundle, False)
            self.assertEqual(b.verify_one_ipa(url, version, bundle, True), checked)
        self.assertEqual(download.call_args_list, [call(url), call(url, if_none_match=tag),
                                                   call(url, if_none_match=tag), call(url)])

    def test_required_plist_values(self):
        with self.assertRaises(ValueError):
            self.probe(self.archive(value={'CFBundleIdentifier': ''}))

    def test_truncated_eocd(self):
        with self.assertRaises((ValueError, RuntimeError)):
            self.probe(self.archive()[:-5])

    def test_central_directory_size_bounds(self):
        data = bytearray(self.archive())
        struct.pack_into('<I', data, data.rfind(b'PK\x05\x06')+12, b.MAX_RESPONSE+1)
        with self.assertRaises(ValueError):
            self.probe(bytes(data))

    def test_crc_rejected(self):
        data = bytearray(self.archive())
        pos = data.find(b'PK\x01\x02')
        struct.pack_into('<I', data, pos+16, 0)
        with self.assertRaises(ValueError):
            self.probe(bytes(data))

    def test_unsupported_compression(self):
        with self.assertRaises(ValueError):
            b.inflate_plist(b'abc', 99, 3)

    def test_decompression_bomb(self):
        raw = b'A' * (b.MAX_PLIST + 1)
        encoder = zlib.compressobj(wbits=-15)
        comp = encoder.compress(raw) + encoder.flush()
        with self.assertRaises(ValueError):
            b.inflate_plist(comp, 8, b.MAX_PLIST)

    def test_compressed_size_mismatch(self):
        with self.assertRaises(ValueError):
            b.inflate_plist(b'abc', 0, 4)


class CacheAndOrderingTests(unittest.TestCase):
    def test_cache_reads_once_and_notices_an_atomic_replacement(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(b, 'CACHE_DIR', directory):
            path = Path(directory) / 'releases.json'
            path.write_text('{"old": []}', encoding='utf-8')
            with patch.object(b.json, 'load', wraps=b.json.load) as load:
                snapshot = b._load('releases.json', {})
                snapshot['local'] = []
                self.assertEqual(b._load('releases.json', {}), {'old': []})
                self.assertEqual(load.call_count, 1)
                temporary = path.with_suffix('.tmp')
                temporary.write_text('{"new": []}', encoding='utf-8')
                temporary.replace(path)
                self.assertEqual(b._load('releases.json', {}), {'new': []})
                self.assertEqual(load.call_count, 2)

    def test_asset_identity_invalidation(self):
        info = {'bundleIdentifier': 'test.app', 'size': 100}
        asset = {'id': 1, 'updated_at': '2026-10-01T01:00:00Z', 'size': 100, 'digest': 'sha256:abc'}
        with tempfile.TemporaryDirectory() as tmp, patch.object(b, 'CACHE_DIR', tmp), patch.object(b, 'probe_ipa', return_value=info) as probe:
            b._save('probes.json', {'https://github.com/a': info})
            b.probe_cached('https://github.com/a', asset=asset)
            b.probe_cached('https://github.com/a', asset=asset)
            self.assertEqual(probe.call_count, 1)
            for field, value in [('id', 2), ('updated_at', '2026-10-02T01:00:00Z'), ('digest', 'sha256:xyz')]:
                changed = dict(asset, **{field: value})
                b.probe_cached('https://github.com/a', asset=changed)
            self.assertEqual(probe.call_count, 4)
            b.probe_cached('https://github.com/a', force=True, asset=changed)
            self.assertEqual(probe.call_count, 5)

    def test_size_mismatch_not_cached(self):
        with patch.object(b, '_load', return_value={}), patch.object(b, '_save') as save, patch.object(b, 'probe_ipa', return_value={'size': 99}), self.assertRaises(ValueError):
            b.probe_cached('https://github.com/a', asset={'size': 100})
        save.assert_not_called()

    def test_missing_identity_never_reused(self):
        with patch.object(b, '_load', return_value={}), patch.object(b, '_save') as save, patch.object(b, 'probe_ipa', return_value={'size': 100}) as probe:
            b.probe_cached('https://github.com/a')
            b.probe_cached('https://github.com/a')
            self.assertEqual(probe.call_count, 2)
            save.assert_not_called()

    def test_package_version_and_build_precede_publication_order(self):
        version = {'version': '2.3.4.10', 'buildVersion': '99.1.2.10', 'publishedAt': '2026-10-01T01:00:00Z'}
        late = dict(version, version='2.3.4.9', buildVersion='999', publishedAt='2026-10-01T02:00:00Z')
        lower_build = dict(version, buildVersion='99.1.2.9', publishedAt=late['publishedAt'])
        self.assertEqual(b.sort_versions([late, lower_build, version]), [version, lower_build, late])
        beta = dict(version, version='5.0.0b6')
        later_beta = dict(beta, version='5.0.0-beta.10', buildVersion='1')
        final = dict(beta, version='5.0.0', buildVersion='1')
        self.assertEqual(b.sort_versions([beta, later_beta, final]), [final, later_beta, beta])

    def test_dated_and_opaque_versions_use_build_date_evidence(self):
        numeric = {'version': '4.9', 'buildVersion': '5', 'buildDate': '2026-11-01'}
        dated = {'version': '2026.11.03', 'buildVersion': '1', 'date': '2026-11-01'}
        opaque = {'version': 'ci-build-1b8f3', 'buildVersion': 'hash42', 'buildDate': '2026-11-04'}
        unknown = dict(opaque, buildDate=None, publishedAt='2026-12-01T01:00:00Z')
        self.assertEqual(b.sort_versions([numeric, opaque, dated]), [opaque, dated, numeric])
        self.assertEqual(b.sort_versions([numeric, unknown]), [numeric, unknown])
        self.assertEqual(b.sort_versions([numeric, dict(dated, version='2026.99.99')])[0], numeric)
        revision = dict(dated, version='2026.11.03.1', buildVersion='8')
        rebuild = dict(revision, buildVersion='12')
        self.assertEqual(b.sort_versions([revision, rebuild]), [rebuild, revision])
        mixed = [numeric, dated, opaque, revision, unknown, rebuild]
        self.assertEqual(b.sort_versions(b.sort_versions(mixed)), b.sort_versions(mixed))

    def test_nightly_dates_and_build_times_with_constant_build_number(self):
        old = {'version': '2.6.1-nightly.20261202.0547', 'buildVersion': '261'}
        latest = dict(old, version='2.6.1-nightly.20261202.0601')
        previous_day = dict(old, version='2.6.1-nightly.20261201.2359')
        self.assertEqual(b.sort_versions([old, previous_day, latest]), [latest, old, previous_day])
        sidestore = dict(old, version='0.7.0-20261027.1507+cd260851')
        self.assertEqual(b.build_date(sidestore), '2026-10-27')

    def test_collect_keeps_all_matching_uploaded_ipas_in_the_configured_track(self):
        def asset(name, state='uploaded'):
            return {'name': name, 'state': state, 'browser_download_url': 'https://example.com/' + name}

        first, second = asset('a.ipa'), asset('b.ipa')
        old = {'published_at': '2026-01-01T00:00:00Z', 'assets': [first]}
        new = dict(old, published_at='2026-02-01T00:00:00Z', assets=[
            asset('App.tipa'), asset('missing.ipa', 'starter'), first, second,
        ])
        beta = dict(new, prerelease=True, assets=[second])
        draft = dict(new, draft=True)
        cfg = {'asset': lambda _: True}
        self.assertEqual(b.collect([old, new, beta, draft], cfg),
                         [(new, first), (new, second), (beta, second), (old, first)])

    def test_avplay_follows_declared_official_versioned_path(self):
        sample = ('当前版本: 2.3.3\n更新时间: 2026-12-16\n'
                  '<a href="https://dl.javrocket.top/v2.3.3/2030303/AvPlay-2.3.3.ipa">iOS</a>')
        with patch.object(b, 'fetch', return_value=(sample.encode(), {})):
            release, = b.avplay_releases('https://javrocket.top')
        asset, = release['assets']; self.assertEqual(asset['expectedBuild'], '2030303')
        self.assertEqual(asset['expectedVersion'], '2.3.3')
        with patch.object(b, 'probe_cached', return_value=BuildSelectionTests.metadata('2.3.3', '2030302')):
            versions, _, _ = b.make_versions([(release, asset)], 'test/app')
        self.assertFalse(versions)
        with patch.object(b, 'fetch', return_value=(sample.replace('dl.javrocket.top/', 'dl.javrocket.top.example/').encode(), {})):
            with self.assertRaises(ValueError):
                b.avplay_releases('https://javrocket.top')
        with patch.object(b, 'fetch', return_value=(sample.replace('/2030303', '').encode(), {})):
            old, = b.avplay_releases('https://javrocket.top')
        self.assertNotIn('expectedBuild', old['assets'][0])

    def test_altstore_uses_flat_feed_build_from_ipa_and_preserves_legacy_ios(self):
        cfg = next(app for app in b.APPS if app['name'] == 'AltStore')
        def version(label, floor):
            return {'version': label, 'minOSVersion': floor, 'size': 100, 'sha256': 'a' * 64,
                    'date': '2026-12-11T01:00:00+08:00',
                    'downloadURL': f'https://cdn.altstore.io/file/altstore/apps/altstore/{label.replace(".", "_")}.ipa'}
        app = {'bundleIdentifier': cfg['bundleIdentifier'], 'version': '1.6.3',
               'versions': [version('2.2.2', '14.0'), version('2.3.4', '17.4'), version('2.3.3', '17.4')]}
        feed = {'apps': [dict(app, bundleIdentifier=app['bundleIdentifier'] + '.Beta'), app]}
        metadata = [BuildSelectionTests.metadata(label, build, app['bundleIdentifier'], floor)
                    for label, build, floor in [('2.3.4', '76', '17.4'), ('2.2.2', '58', '14.0')]]
        with patch.object(b, 'fetch', return_value=(json.dumps(feed).encode(), {})),                 patch.object(b, 'verify_catalog_ipa', side_effect=metadata) as probe:
            releases = b.altstore_releases(cfg, 1, False)
        self.assertEqual(probe.call_count, 2)
        versions, bundle, failed = b.make_versions(b.collect(releases, cfg), cfg['repo'], cfg['bundleIdentifier'])
        self.assertFalse(failed)
        self.assertEqual(bundle, cfg['bundleIdentifier'])
        self.assertEqual([(v['version'], v['buildVersion']) for v in versions], [('2.3.4', '76'), ('2.2.2', '58')])

    def test_delta_feed_verifies_digestless_packages_with_bounded_probes(self):
        cfg = {'name': 'Delta', 'repo': 'RILEYTESTUT/Delta', 'bundleIdentifier': 'com.rileytestut.Delta',
               'asset': lambda _: True, 'developerName': 'Riley', 'subtitle': 'Emulator',
               'description': 'Delta', 'tintColor': '#123456', 'category': 'games',
               'altSourceURL': 'https://apps.altstore.io/', 'altStoreAssetPath': 'delta'}
        def row(label, build, floor, size):
            url = f'https://cdn.altstore.io/file/altstore/apps/delta/{label.replace(".", "_")}.ipa'
            return {'version': label, 'buildVersion': build, 'minOSVersion': floor, 'size': size,
                    'date': '2026-12-11T01:00:00+08:00', 'downloadURL': url}
        latest = row('2.0.1', '201', '17.0', 200 * 1024 * 1024)
        legacy = row('1.7.1', '171', '14.0', 100)
        unsafe = dict(row('9.0', '9', '17.0', 100), downloadURL='https://example.com/9_0.ipa')
        bad_digest = dict(row('8.0', '8', '17.0', 100), sha256='invalid')
        feed = {'apps': [{'bundleIdentifier': cfg['bundleIdentifier'], 'versions': [unsafe, bad_digest, latest, legacy]}]}
        metadata = [dict(BuildSelectionTests.metadata(item['version'], item['buildVersion'], cfg['bundleIdentifier'],
                                                       item['minOSVersion']), size=item['size'])
                    for item in (latest, legacy)]
        with (patch.object(b, 'APPS', [cfg]), patch.object(b, 'fetch', return_value=(json.dumps(feed).encode(), {})),
              patch.object(b, 'probe_ipa', side_effect=metadata) as ranged,
              patch.object(b, 'verify_catalog_ipa') as download,
              patch.object(b, 'get_releases') as github):
            source, _ = b.build()
        ranged.assert_has_calls([call(latest['downloadURL']), call(legacy['downloadURL'])])
        self.assertEqual(ranged.call_count, 2)
        download.assert_not_called()
        github.assert_not_called()
        app, = source['apps']
        self.assertEqual(b.repo_of(app).casefold(), cfg['repo'].casefold())
        self.assertEqual([v['version'] for v in app['versions']], ['2.0.1', '1.7.1'])
        self.assertTrue(all('assetDigest' not in v for v in app['versions']))

        for field, incorrect in [('bundleIdentifier', cfg['bundleIdentifier'].lower()), ('version', '2.0.2'),
                                 ('buildVersion', '202'), ('minOSVersion', '18.0'), ('size', 99)]:
            with (self.subTest(field=field), patch.object(b, 'fetch', return_value=(json.dumps(feed).encode(), {})),
                  patch.object(b, 'probe_ipa', side_effect=[dict(metadata[0], **{field: incorrect}), metadata[1]])):
                releases = b.altstore_releases(cfg, 1, False)
                self.assertEqual([r['tag_name'] for r in releases], ['v1.7.1'])

        digest = 'a' * 64
        signed = dict(feed['apps'][0], versions=[dict(latest, sha256=digest)])
        with (patch.object(b, 'fetch', return_value=(json.dumps({'apps': [signed]}).encode(), {})),
              patch.object(b, 'probe_ipa') as ranged,
              patch.object(b, 'verify_catalog_ipa', return_value=metadata[0]) as download):
            release, = b.altstore_releases(cfg, 1, True)
        ranged.assert_not_called()
        download.assert_called_once_with(latest['downloadURL'], latest['size'], digest, True,
                                         max_size=b.DELTA_MAX_IPA)
        self.assertEqual(release['assets'][0]['digest'], 'sha256:' + digest)

        request = urllib.request.Request(latest['downloadURL'])
        with self.assertRaisesRegex(b.InvalidIPA, 'Unexpected redirect'):
            b.SafeRedirect().redirect_request(request, None, 302, '', {}, 'https://example.com/2_0_1.ipa')

        github_release = BuildSelectionTests.release('v1.6', '2026-12-01', ['Delta', 'different-package'])
        def github_probe(url, *_args, **_kwargs):
            bundle = cfg['bundleIdentifier'] if url.endswith('/Delta.ipa') else 'unrelated.app'
            return BuildSelectionTests.metadata('1.6', '160', bundle, '14.0')

        with (patch.object(b, 'APPS', [cfg]), patch.object(b, 'fetch', side_effect=TimeoutError('feed offline')),
              patch.object(b, 'get_releases', return_value=[github_release]) as github,
              patch.object(b, 'probe_cached', side_effect=github_probe)):
            source, _ = b.build()
        github.assert_called_once_with(cfg['repo'], False)
        app, = source['apps']
        self.assertEqual(app['bundleIdentifier'], cfg['bundleIdentifier'])
        self.assertTrue(app['downloadURL'].endswith('/Delta.ipa'))

    def test_release_cache_preserves_identity_timestamp(self):
        r = {'tag': 'v1', 'pre': False, 'draft': False, 'date': '2026-10-01',
             'published_at': '2026-10-01T12:34:56Z', 'ipas': [{'name': 'a.ipa', 'size': 100, 'url': 'https://github.com/a',
             'id': 1, 'updated_at': '2026-10-02T12:00:00Z', 'digest': 'sha256:x'}]}
        converted = b.normalize_cached(r)
        self.assertEqual(converted['published_at'], r['published_at'])
        self.assertEqual(converted['assets'][0]['id'], 1)


class BuildSelectionTests(unittest.TestCase):
    @staticmethod
    def release(tag, date, assets, **fields):
        return dict(fields, tag_name=tag, published_at=date + 'T00:00:00Z', assets=[
            {'name': name + '.ipa', 'browser_download_url': f'https://example.com/{tag}/{name}.ipa'}
            for name in assets
        ])

    @staticmethod
    def metadata(version, build, bundle='test.app', min_os='15.0'):
        return {'version': version, 'buildVersion': build, 'bundleIdentifier': bundle,
                'minOSVersion': min_os, 'size': 100}

    def generate(self, records, metadata, previous=None, per_app=1, **settings):
        cfg = dict(settings, name='Test', repo='test/app', asset=lambda _: True,
                   developerName='Test', subtitle='Test', description='Test', tintColor='#123456', category='books')

        def probe(url, *_args, **_kwargs):
            result = metadata[url.rsplit('/', 1)[-1]]
            if isinstance(result, Exception):
                raise result
            return result

        with (patch.object(b, 'APPS', [cfg]), patch.object(b, 'get_releases', return_value=records),
              patch.object(b, 'load_previous', return_value={('test/app', 'test.app'): previous} if previous else {}),
              patch.object(b, 'probe_cached', side_effect=probe)):
            source, carried = b.build(prev_path='previous.json', per_app=per_app)
        self.assertEqual(v.validate(source), [])
        return source['apps'][0], carried

    def test_venerax_verified_final_supersedes_numbered_beta_only_in_same_family(self):
        cfg = next(c for c in b.APPS if c["repo"] == "Kyosee/VeneraX")
        settings = {key: cfg[key] for key in ("supersedeNumberedBetas", "compatTag")}
        beta = self.release('v3.0.8-beta.1', '2026-12-29', ['beta'], prerelease=True)
        final = self.release('v3.0.8', '2027-01-01', ['final'], prerelease=False)
        compat = self.release('v2.1.11', '2026-07-01', ['compat'], prerelease=False)
        metadata = {'beta.ipa': self.metadata('3.0.8.1', '274', min_os='15.1'),
                    'final.ipa': self.metadata('3.0.8', '275', min_os='15.1'),
                    'compat.ipa': self.metadata('2.1.11', '227', min_os='14.0')}
        previous, _ = self.generate([beta, compat], metadata, **settings)
        self.assertEqual(previous['version'], '3.0.8.1')
        baseline, _ = self.generate([final, beta, compat], metadata, previous=previous)
        self.assertEqual(baseline['version'], '3.0.8.1')
        app, _ = self.generate([final, beta, compat], metadata, previous=previous, **settings)
        self.assertEqual([(r['version'], r['buildVersion']) for r in app['versions']],
                         [('3.0.8', '275'), ('2.1.11', '227')])
        self.assertEqual(app['releaseChannels'][0]['releases'], app['versions'])
        self.assertEqual(app['versions'][1], previous['versions'][1])
        self.assertEqual(app['versions'][0]['downloadURL'], final['assets'][0]['browser_download_url'])
        self.assertFalse(app.get('beta'))
        from simulate_client import resolve_altstore, resolve_sidestore, resolve_livecontainer
        for ios, build in [('15.1', '275'), ('14.0', '227')]:
            self.assertEqual(resolve_altstore(app, ios)['buildVersion'], build)
            for enabled in (False, True):
                self.assertEqual(resolve_sidestore(app, enabled, ios=ios)[0][0]['buildVersion'], build)
        self.assertEqual(resolve_livecontainer(app)[0]['buildNumber'], '275')
        future = self.release('v3.0.9-beta.1', '2027-01-02', ['future'], prerelease=True)
        future_meta = dict(metadata, **{'future.ipa': self.metadata('3.0.9.1', '276', min_os='15.1')})
        newer, _ = self.generate([future, final, beta, compat], future_meta, **settings)
        self.assertEqual(newer['version'], '3.0.9.1')
        self.assertTrue(newer['beta'])

        # A higher/equal-build beta, incompatible final, differently named final,
        # or failed final probe provides no valid supersession evidence.
        for replacement in (self.metadata('3.0.8', '274', min_os='15.1'),
                            self.metadata('3.0.8', '273', min_os='15.1'),
                            self.metadata('3.0.8', '275', min_os='16.0'),
                            self.metadata('3.0.8.0', '275', min_os='15.1'),
                            TimeoutError('temporary'), b.InvalidIPA('bad package')):
            with self.subTest(replacement=replacement):
                still_beta, _ = self.generate([final, beta, compat], dict(metadata, **{
                    'final.ipa': replacement}), **settings)
                self.assertEqual(still_beta['version'], '3.0.8.1')
        # A transient final probe failure must not switch a published verified
        # final back to its old beta, nor revive a rejected predecessor.
        restored, _ = self.generate([final, beta, compat], dict(metadata, **{
            'final.ipa': TimeoutError('temporary')}), previous=app, **settings)
        self.assertEqual(restored, app)
        restored, _ = self.generate([final, compat], dict(metadata, **{
            'beta.ipa': TimeoutError('temporary')}), previous=previous, **settings)
        self.assertEqual(restored, app)

    def test_madeira_cautions_survive_summary_cutoff_only_for_build_233(self):
        cfg = next(c for c in b.APPS if c["name"] == "Madeira")
        settings = {"releaseNotePrefixes": cfg["releaseNotePrefixes"]}
        current = self.release('v0.3.0', '2026-12-24', ['current'], body='A' * 900)
        compat = self.release('v0.1.3', '2026-12-01', ['compat'], body='Earlier release')
        meta = {'current.ipa': self.metadata('0.3.0', '233', min_os='18.0'),
                'compat.ipa': self.metadata('0.1.3', '4', min_os='17.0')}
        app, _ = self.generate([current, compat], meta, **settings)
        baseline, _ = self.generate([current, compat], meta)
        head = app['versions'][0]
        notes = head['localizedDescription']
        self.assertIn('Send crash reports', notes)
        self.assertIn('234、235 或 236', notes)
        self.assertIn('较旧的 build 233', notes)
        self.assertLessEqual(len(notes), 701)
        self.assertEqual(app['releaseChannels'][0]['releases'], app['versions'])
        self.assertEqual(app['versionDescription'], notes)
        self.assertEqual(app['versions'][1], baseline['versions'][1])
        self.assertEqual({k: v for k, v in head.items() if k != 'localizedDescription'},
                         {k: v for k, v in baseline['versions'][0].items() if k != 'localizedDescription'})
        self.assertEqual(b.with_release_note_prefix(head, settings), head)
        other_build = dict(baseline['versions'][0], buildVersion='234')
        self.assertEqual(b.with_release_note_prefix(other_build, settings), other_build)

        # The later release has its own caution, not the build-233 downgrade warning.
        newest = self.release('v0.3.3', '2026-12-24', ['newest'], body='B' * 900)
        newer, _ = self.generate([newest, compat], dict(meta, **{
            'newest.ipa': self.metadata('0.3.3', '236', min_os='18.0')}), **settings)
        self.assertIn('Send crash reports', newer['versionDescription'])
        self.assertIn('nightly 0.2.236', newer['versionDescription'])
        self.assertNotIn('较旧的 build 233', newer['versionDescription'])
        self.assertEqual(newer['releaseChannels'][0]['releases'], newer['versions'])
        self.assertEqual(newer['versions'][1], baseline['versions'][1])

    def test_madeira_recurring_disclosure_survives_cold_warm_and_restored_notes(self):
        cfg = next(c for c in b.APPS if c["name"] == "Madeira")
        settings = {key: cfg[key] for key in ("releaseNotePrefixes", "releaseNoteDisclosures")}
        disclosure, = cfg["releaseNoteDisclosures"]
        # The actual 0.3.6 disclosure crossed the 2,000-character cache boundary.
        body = 'A' * 1964 + '\n- ' + disclosure + '\n' + 'B' * 900
        future = self.release('v0.3.7', '2026-12-26', ['future'], body=body,
                              draft=False, prerelease=False)
        future['assets'][0].update(size=100, id=123, digest='sha256:' + 'a' * 64)
        cache = {}
        with (patch.object(b, 'APPS', [cfg]), patch.object(b, '_load', return_value=cache),
              patch.object(b, '_save'), patch.object(b, 'gh_json', return_value=[future]) as fetch):
            cold = b.get_releases(cfg['repo'], refresh=True)
            warm = b.get_releases(cfg['repo'])
            fetch.assert_called_once()
        self.assertEqual(warm[0]['body'], b.cached_release_body(future, cfg))
        self.assertIn(disclosure, warm[0]['body'])
        self.assertEqual(len(b.cached_release_body(future, {})), 2000)
        self.assertEqual(b.cached_release_body(warm[0], cfg), warm[0]['body'])
        compat = self.release('v0.1.3', '2026-12-01', ['compat'], body='Earlier release')
        meta = {'future.ipa': self.metadata('0.3.7', '307', min_os='18.0'),
                'compat.ipa': self.metadata('0.1.3', '4', min_os='17.0')}
        app, _ = self.generate(cold + [compat], meta, **settings)
        cached, _ = self.generate(warm + [compat], meta, **settings)
        baseline, _ = self.generate(cold + [compat], meta)
        self.assertEqual(app, cached)
        note = app['versionDescription']
        self.assertTrue(note.startswith('上游提醒：每次运行游戏后'))
        self.assertEqual(note.count('Send crash reports'), 1)
        self.assertNotIn('nightly', note)
        self.assertEqual(app['releaseChannels'][0]['releases'], app['versions'])
        self.assertEqual(app['versions'][1], baseline['versions'][1])
        self.assertEqual({k: v for k, v in app['versions'][0].items() if k != 'localizedDescription'},
                         {k: v for k, v in baseline['versions'][0].items() if k != 'localizedDescription'})
        restored, _ = self.generate(warm + [compat], dict(meta, **{
            'future.ipa': TimeoutError('temporary')}), previous=app, **settings)
        self.assertEqual(restored['versionDescription'], note)
        self.assertEqual(restored['versions'][0], app['versions'][0])
        # New releases without the full statement, or with it hidden in a
        # comment, must not acquire a warning from a previous selected release.
        for raw in ['A' * 3000, 'A' * 2500 + '\n<!--\n- ' + disclosure + '\n-->']:
            unseen = dict(future, body=raw)
            unmarked, _ = self.generate([unseen, compat], meta, **settings)
            expected, _ = self.generate([unseen, compat], meta)
            self.assertEqual(unmarked, expected)
            self.assertEqual(b.cached_release_body(unseen, cfg), raw[:2000])
        # Known build 306 has a verified fallback for the pre-upgrade cache.
        current = self.release('v0.3.6', '2026-12-24', ['current'], body=body[:2000])
        existing, _ = self.generate([current, compat], dict(meta, **{
            'current.ipa': self.metadata('0.3.6', '306', min_os='18.0')}), **settings)
        self.assertTrue(existing['versionDescription'].startswith('上游提醒：每次运行游戏后'))
        self.assertNotIn('nightly', existing['versionDescription'])

    def test_miniwatts_and_twindesk_notes_only_for_verified_builds(self):
        cases = [
            ('MiniWatts', 'v1.8.0', '30', '1.8.0', '17.0',
             ['普通充电记录无需开启', '向 Apple 共享设备分析数据', 'iPhone Air（iOS 27）']),
            ('TwinDesk', 'v3.5.1', '177', '3.5.1', '16.0',
             ['Android 13', '无线调试或 USB', '不适用于 iPhone/iPad']),
        ]
        for name, tag, build, version, floor, required in cases:
            with self.subTest(name=name):
                cfg = next(c for c in b.APPS if c["name"] == name)
                settings = {"releaseNotePrefixes": cfg["releaseNotePrefixes"]}
                current = self.release(tag, '2026-12-26', ['current'], body='A' * 1500)
                meta = {'current.ipa': self.metadata(version, build, min_os=floor)}
                app, _ = self.generate([current], meta, **settings)
                baseline, _ = self.generate([current], meta)
                head = app['versions'][0]
                self.assertTrue(app['versionDescription'].startswith('上游提醒：'))
                for text in required:
                    self.assertIn(text, app['versionDescription'])
                self.assertEqual(app['versionDescription'], head['localizedDescription'])
                self.assertEqual(app['releaseChannels'][0]['releases'], app['versions'])
                self.assertEqual({k: v for k, v in head.items() if k != 'localizedDescription'},
                                 {k: v for k, v in baseline['versions'][0].items() if k != 'localizedDescription'})
                self.assertEqual(b.with_release_note_prefix(head, settings), head)
                changed = dict(baseline['versions'][0], buildVersion='999')
                self.assertEqual(b.with_release_note_prefix(changed, settings), changed)
                changed = dict(baseline['versions'][0], releaseTag='v9.9.9')
                self.assertEqual(b.with_release_note_prefix(changed, settings), changed)

    def test_flectar_database_migration_warning_only_for_beta_2_build_1001002(self):
        cfg = next(c for c in b.APPS if c.get("bundleIdentifier") == "com.flectar.mail")
        settings = {"releaseNotePrefixes": cfg["releaseNotePrefixes"]}
        current = self.release('v0.1.0-beta.2', '2026-12-24', ['current'],
                               body='A' * 900, prerelease=True)
        meta = {'current.ipa': self.metadata('0.1.0', '1001002', min_os='17.0')}
        app, _ = self.generate([current], meta, **settings)
        baseline, _ = self.generate([current], meta)
        head = app['versions'][0]
        notes = head['localizedDescription']
        self.assertTrue(notes.startswith('上游提醒：Beta 2 首次启动会升级本机数据库'))
        self.assertIn('Beta 1 无法打开升级后的数据库', notes)
        self.assertLessEqual(len(notes), 701)
        self.assertEqual(app['releaseChannels'][0]['releases'], app['versions'])
        self.assertEqual(app['versionDescription'], notes)
        self.assertEqual({k: v for k, v in head.items() if k != 'localizedDescription'},
                         {k: v for k, v in baseline['versions'][0].items() if k != 'localizedDescription'})
        self.assertEqual(b.with_release_note_prefix(head, settings), head)
        for tag, build in [('v0.1.0-beta.1', '1001001'), ('v0.1.0-beta.2', '1001003'),
                           ('v0.1.0-beta.3', '1001002')]:
            with self.subTest(tag=tag, build=build):
                version = dict(baseline['versions'][0], releaseTag=tag, buildVersion=build)
                self.assertEqual(b.with_release_note_prefix(version, settings), version)

    def test_youproextra_higher_version_published_first_and_ios16_compatibility(self):
        compat = self.release('youproextra-ipa2', '2026-11-23', ['ios16'])
        newer = self.release('youproextra-ipa3', '2026-11-23', ['wrong-bundle', 'ios17'])
        compat['published_at'] = '2026-11-23T00:34:29Z'
        newer['published_at'] = '2026-11-23T00:20:10Z'
        meta = {'ios16.ipa': self.metadata('21.33.6', '21.33.6', min_os='16.0'),
                'wrong-bundle.ipa': self.metadata('90.0', '90.0', bundle='another.app'),
                'ios17.ipa': self.metadata('21.47.6', '21.47.6', min_os='17.0')}
        app, _ = self.generate([newer, compat], meta, bundleIdentifier='test.app', compatTag=compat['tag_name'])
        self.assertEqual([v['releaseTag'] for v in app['versions']], ['youproextra-ipa3', 'youproextra-ipa2'])
        self.assertEqual([v['minOSVersion'] for v in app['releaseChannels'][0]['releases']], ['17.0', '16.0'])
        self.assertEqual(app['version'], '21.47.6')

    def test_rolling_prerelease_wins_for_all_clients_without_opt_in(self):
        stable = self.release('app-v2.0.6-118', '2026-12-02', ['stable'])
        rolling = self.release('app-pre-release', '2026-12-02', ['nightly'], prerelease=True)
        rolling['assets'][0].update(updated_at='2026-12-16T20:14:02Z', digest='sha256:' + 'a' * 64)
        deps = self.release('linux-native-deps', '2026-12-10', [])
        bad = self.release('nightly', '2026-12-17', ['wrong-platform'], prerelease=True)
        meta = {'stable.ipa': self.metadata('2.0.6', '118', min_os='15.5'),
                'nightly.ipa': self.metadata('2.0.7', '119351', min_os='15.5'),
                'wrong-platform.ipa': ValueError('not an iOS app')}
        app, _ = self.generate([deps, stable, rolling, bad], meta)
        head = app['versions'][0]
        self.assertEqual((app['version'], head['buildVersion'], head['date']), ('2.0.7', '119351', '2026-12-16'))
        self.assertEqual(head['releasePublishedAt'], '2026-12-02T00:00:00Z')
        self.assertTrue(head['prerelease'])
        self.assertTrue(app['beta'])
        self.assertEqual(app['releaseChannels'][0]['releases'][0], head)
        app, _ = self.generate([rolling], meta)
        self.assertEqual(app['version'], '2.0.7')

    def test_altstore_and_sidestore_pick_compatibility_livecontainer_keeps_head(self):
        import simulate_client as client
        current = self.release('nightly', '2026-12-16', ['current'], prerelease=True)
        legacy = self.release('legacy', '2026-12-13', ['legacy'])
        app, _ = self.generate([current, legacy], {'current.ipa': self.metadata('3.0', '320', min_os='17.0'),
                                                   'legacy.ipa': self.metadata('2.0', '262', min_os='14.0')})
        self.assertEqual(client.resolve_altstore(app, '16.0')['buildVersion'], '262')
        self.assertEqual(client.resolve_sidestore(app, True, ios='16.0')[0][0]['buildVersion'], '262')
        self.assertEqual(client.resolve_sidestore(app, False, ios='17.0')[0][0]['buildVersion'], '320')
        self.assertEqual(client.resolve_livecontainer(app)[0]['buildVersion'], '320')

    def test_same_tag_rebuild_beats_old_copy_and_checksum_dedupes(self):
        initial = self.release('nightly', '2026-12-01', ['a'], prerelease=True)
        initial['assets'][0].update(digest='sha256:' + 'a' * 64, updated_at='2026-12-01T07:00:00Z')
        meta = {name: self.metadata('2.0', '7') for name in ('a.ipa', 'mirror.ipa', 'rebuilt.ipa')}
        old, _ = self.generate([initial], meta)
        same = self.release('copy', '2026-12-04', ['mirror'])
        same['assets'][0].update(digest='sha256:' + 'a' * 64, updated_at='2026-12-04T07:00:00Z')
        rebuilt = self.release('nightly', '2026-12-01', ['a', 'rebuilt'], prerelease=True)
        rebuilt['assets'][0].update(digest='sha256:' + 'b' * 64, updated_at='2026-12-03T07:00:00Z')
        rebuilt['assets'][1].update(digest='sha256:' + 'b' * 64, updated_at='2026-12-03T07:00:00Z')
        app, _ = self.generate([same, rebuilt], meta, previous=old, per_app=5)
        self.assertEqual(len(app['versions']), 1)
        self.assertEqual(app['versions'][0]['assetDigest'], 'sha256:' + 'b' * 64)
        self.assertEqual(app['versions'][0]['downloadURL'], old['downloadURL'])

    def test_moviepilot_standard_only_with_same_build_and_reuploaded_assets(self):
        cfg = next(c for c in b.APPS if c.get("bundleIdentifier") == "com.moviepilot.app")
        tag, build = 'v2.2.1', '54'
        standard = 'MoviePilot-2.2.1-ios-unsigned'
        legacy = 'MoviePilot-2.2.1-ios-legacy-unsigned'
        tv = 'MoviePilot-2.2.1-tvos-unsigned'
        original = self.release(tag, '2026-12-27', [legacy, standard, tv],
                                body='A' * 2200 + f'\n| `{legacy}.ipa` | iOS / iPadOS 16–17.3，小组件需 iOS 17，重签时保持 App Groups 一致。 |')
        for i, a in enumerate(original['assets']):
            a.update(id=100+i, digest='sha256:' + str(i)*64, created_at='2026-12-27T06:00:00Z',
                     state='uploaded', size=100,
                     browser_download_url=f'https://github.com/{cfg["repo"]}/releases/download/{tag}/{a["name"]}')
        metadata = {name+'.ipa': self.metadata('2.2.1', build, cfg['bundleIdentifier'], floor)
                    for name, floor in [(standard, '17.4'), (legacy, '16.0'), (tv, '17.4')]}
        older_standard = 'MoviePilot-2.1.3-ios-unsigned'
        older = self.release('v2.1.3', '2026-12-10', [older_standard], body='older')
        metadata[older_standard+'.ipa'] = self.metadata('2.1.3', '49', cfg['bundleIdentifier'], '16.0')
        def probe(url, *_args, **_kwargs):
            return metadata[url.rsplit('/', 1)[-1]]
        def generate(release, previous=None):
            previous_map = {(cfg['repo'].casefold(), cfg['bundleIdentifier']): previous} if previous else {}
            with (patch.object(b, 'APPS', [cfg]), patch.object(b, 'get_releases', return_value=[release, older]),
                  patch.object(b, 'load_previous', return_value=previous_map),
                  patch.object(b, 'probe_cached', side_effect=probe) as fetch,
                  patch.object(b, 'icon_url_ok', return_value=True)):
                source, _ = b.build(prev_path='previous.json', per_app=5)
            self.assertEqual(v.validate(source), [])
            self.assertTrue(all(call.args[0].endswith(('/'+standard+'.ipa', '/'+older_standard+'.ipa',
                                                       '/'+legacy+'.ipa'))
                                for call in fetch.call_args_list))
            self.assertEqual(sum(call.args[0].endswith('/'+legacy+'.ipa') for call in fetch.call_args_list), 1)
            return source['apps'][0]
        app = generate(original)
        self.assertEqual(len(app['versions']), 1)
        self.assertEqual(app['minOSVersion'], '17.4')
        self.assertTrue(app['downloadURL'].endswith(standard+'.ipa'))
        self.assertIn(legacy+'.ipa', app['versionDescription'])
        self.assertIn('16–17.3', app['versionDescription'])
        self.assertEqual(app['releaseChannels'][0]['releases'], app['versions'])

        # A previously published legacy row at the same build must not be
        # restored as a compatibility choice, even with a different digest.
        prior = copy.deepcopy(app)
        legacy_asset = original['assets'][0]
        old_legacy = dict(app['versions'][0], downloadURL=legacy_asset['browser_download_url'],
                          minOSVersion='16.0', assetID='100', assetDigest=legacy_asset['digest'])
        prior['versions'].append(old_legacy)
        prior['releaseChannels'][0]['releases'].append(old_legacy)
        reuploaded = copy.deepcopy(original)
        reuploaded['assets'][1].update(id=999, digest='sha256:'+'f'*64,
                                        created_at='2026-12-28T03:00:00Z')
        current = generate(reuploaded, prior)
        self.assertEqual(len(current['versions']), 1)
        self.assertEqual(current['versions'][0]['assetID'], '999')
        self.assertEqual(current['versions'][0]['assetDigest'], 'sha256:'+'f'*64)
        self.assertEqual(current['versions'][0]['buildVersion'], build)
        with patch.object(b, 'probe_cached') as probe_prior:
            self.assertEqual(b.restore_previous(prior, current['versions'], {}, cfg['bundleIdentifier'], cfg), [])
            probe_prior.assert_not_called()

    def test_moviepilot_manual_note_follows_verified_release_and_disappears_without_asset(self):
        cfg = next(c for c in b.APPS if c.get("bundleIdentifier") == "com.moviepilot.app")
        bundle = cfg['bundleIdentifier']
        def release(label, build, floor='17.4', legacy_floor='16.0'):
            tag = f'v{label}'
            stem = f'MoviePilot-{label}-ios'
            standard, legacy = stem+'-unsigned', stem+'-legacy-unsigned'
            row = f'| `{legacy}.ipa` | iOS / iPadOS 16–17.3，小组件需 iOS 17，重签时保持 App Groups 一致。 |'
            rel = self.release(tag, '2026-12-28', [standard, legacy], body='B'*2400+'\n'+row)
            for i, a in enumerate(rel['assets']):
                a.update(id=int(build)*10+i, digest='sha256:'+f'{int(build)*10+i:064x}', size=100, state='uploaded',
                         created_at='2026-12-28T01:00:00Z', updated_at='2026-12-28T01:00:00Z',
                         browser_download_url=f'https://github.com/{cfg["repo"]}/releases/download/{tag}/{a["name"]}')
            meta = {standard+'.ipa': self.metadata(label, build, bundle, floor),
                    legacy+'.ipa': self.metadata(label, build, bundle, legacy_floor)}
            return rel, meta
        def generate(rels, metadata, previous=None):
            def probe(url, *_args, **_kwargs):
                result = metadata[url.rsplit('/', 1)[-1]]
                if isinstance(result, Exception):
                    raise result
                return result
            previous_map = {(cfg['repo'].casefold(), bundle): previous} if previous else {}
            with (patch.object(b, 'APPS', [cfg]), patch.object(b, 'get_releases', return_value=rels),
                  patch.object(b, 'load_previous', return_value=previous_map),
                  patch.object(b, 'probe_cached', side_effect=probe) as probes,
                  patch.object(b, 'icon_url_ok', return_value=True)):
                source, _ = b.build(prev_path='previous.json', per_app=5)
            self.assertEqual(v.validate(source), [])
            app = source['apps'][0]
            self.assertEqual(len(app['versions']), 1)
            self.assertEqual(app['releaseChannels'][0]['releases'], app['versions'])
            self.assertEqual(app['versionDescription'], app['versions'][0]['localizedDescription'])
            self.assertNotIn('legacy', app['downloadURL'])
            return app, [call.args[0] for call in probes.call_args_list]
        old, old_meta = release('2.2.1', '54')
        current, meta = release('2.2.2', '61')
        older, _ = generate([old], old_meta)
        cold, seen = generate([current, old], {**old_meta, **meta}, older)
        legacy_url = current['assets'][1]['browser_download_url']
        self.assertIn(legacy_url, cold['versionDescription'])
        self.assertNotIn(old['assets'][1]['browser_download_url'], cold['versionDescription'])
        self.assertIn('16–17.3', cold['versionDescription'])
        self.assertIn('小组件需 iOS 17', cold['versionDescription'])
        self.assertIn('保持 App Groups 一致', cold['versionDescription'])
        self.assertEqual(seen.count(legacy_url), 1)
        self.assertNotIn(old['assets'][1]['browser_download_url'], seen)
        self.assertEqual(cold['versions'][0]['assetID'], str(current['assets'][0]['id']))

        cached = dict(current, body=b.cached_release_body(current, cfg))
        warm, _ = generate([cached], meta, cold)
        self.assertEqual(warm['versions'], cold['versions'])
        # Missing, unuploaded or wrong-release URL is not probed and no
        # previously published direct link is carried into the new result.
        for assets in ([current['assets'][0]],
                       [current['assets'][0], dict(current['assets'][1], state='new')],
                       [current['assets'][0], dict(current['assets'][1],
                         browser_download_url=old['assets'][1]['browser_download_url'])]):
            with self.subTest(assets=assets):
                missing, probes = generate([dict(current, assets=assets), old], {**old_meta, **meta}, cold)
                self.assertNotIn(legacy_url, missing['versionDescription'])
                self.assertNotIn('兼容包提示：', missing['versionDescription'])
                self.assertFalse(any('-legacy-' in url for url in probes))
        for invalid in (dict(meta[current['assets'][1]['name']], buildVersion='62'),
                        dict(meta[current['assets'][1]['name']], version='2.2.3'),
                        dict(meta[current['assets'][1]['name']], bundleIdentifier='wrong.app'),
                        dict(meta[current['assets'][1]['name']], minOSVersion='17.4'),
                        dict(meta[current['assets'][1]['name']], size=99),
                        TimeoutError('legacy probe timeout')):
            with self.subTest(invalid=invalid):
                negative, _ = generate([current], {**meta, current['assets'][1]['name']: invalid}, cold)
                self.assertNotIn(legacy_url, negative['versionDescription'])
                self.assertEqual(negative['downloadURL'], cold['downloadURL'])
        # A restored standard version may contain a prior generated prefix;
        # it is removed when fresh release metadata no longer lists that asset.
        self.assertNotIn(legacy_url, b.with_moviepilot_legacy_note(
            cold['versions'][0], cfg, [dict(current, assets=current['assets'][:1])])['localizedDescription'])
        # A future release can have different minima; do not invent a range or
        # carry the former widget requirement when the official table changes.
        future, future_meta = release('2.3.0', '70', floor='18.1', legacy_floor='17.0')
        future['body'] = 'Future release with changed requirements'
        new, _ = generate([future], future_meta, cold)
        self.assertIn('18.1+ 标准版', new['versionDescription'])
        self.assertIn('最低 iOS/iPadOS 17.0', new['versionDescription'])
        self.assertNotIn('16–17.3', new['versionDescription'])
        self.assertNotIn('小组件需', new['versionDescription'])
        self.assertIn(future['assets'][1]['browser_download_url'], new['versionDescription'])

    def test_same_build_digest_change_does_not_override_newer_verified_build_date(self):
        newest = self.release('newest', '2026-12-16', ['newest'], body='Build Date: 2026-12-16')
        late = self.release('late', '2026-12-17', ['late'], body='Build Date: 2026-12-15')
        newest['assets'][0].update(digest='sha256:' + 'a' * 64, created_at='2026-12-16T01:00:00Z')
        late['assets'][0].update(digest='sha256:' + 'b' * 64, created_at='2026-12-17T01:00:00Z')
        app, _ = self.generate([late, newest], {n: self.metadata('3.0', '42') for n in ('late.ipa', 'newest.ipa')})
        self.assertTrue(app['downloadURL'].endswith('/newest.ipa'))

    def test_intermediate_compatibility_does_not_disappear_on_timeout(self):
        newest = self.release('v3', '2026-12-16', ['newest'])
        middle = self.release('v2', '2026-12-15', ['middle'])
        oldest = self.release('v1', '2026-12-14', ['oldest'])
        meta = {key: self.metadata(version, '42', min_os=floor) for key, version, floor in
                [('newest.ipa', '3.0', '18.0'), ('middle.ipa', '2.0', '15.0'), ('oldest.ipa', '1.0', '12.0')]}
        old, _ = self.generate([newest, middle, oldest], meta, compatTag='v2')
        meta['middle.ipa'] = TimeoutError('temporary range failure')
        with patch.object(b, 'gh_json', side_effect=TimeoutError('temporary release lookup')):
            app, _ = self.generate([newest, middle, oldest], meta, previous=old, compatTag='v2')
        from simulate_client import resolve_altstore
        self.assertEqual(resolve_altstore(app, '15.0')['version'], '2.0')
        self.assertEqual(resolve_altstore(app, '12.0')['version'], '1.0')

    def test_explicit_build_date_beats_release_page_timestamps(self):
        old = self.release('edited', '2026-11-30', ['old'], body='- Build Date: 2026-11-20')
        new = self.release('new', '2026-11-27', ['new'], body='- Build Date: 2026-11-27')
        old['updated_at'] = '2026-12-01T00:00:00Z'
        app, _ = self.generate([old, new], {key: self.metadata('1.3.3', '42') for key in ('old.ipa', 'new.ipa')})
        self.assertEqual(app['versions'][0]['buildDate'], '2026-11-27')
        self.assertEqual(app['versions'][0]['releaseTag'], 'new')

    def test_replaced_current_url_with_wrong_bundle_is_not_carried_as_usable(self):
        newer = self.release('nightly', '2026-12-16', ['current'])
        older = self.release('old', '2026-12-15', ['low'])
        meta = {'current.ipa': self.metadata('2.0.0', '320'),
                'low.ipa': self.metadata('2.0.0', '262', min_os='14.0')}
        old, _ = self.generate([newer, older], meta, bundleIdentifier='test.app')
        meta['current.ipa'] = self.metadata('2.0.0', '333', bundle='other.app')
        app, _ = self.generate([newer, older], meta, previous=old, bundleIdentifier='test.app')
        self.assertEqual(app['versions'][0]['buildVersion'], '262')
        self.assertTrue(all(v['downloadURL'] != old['downloadURL'] for v in app['versions']))
        app, _ = self.generate([newer], meta, previous=old, bundleIdentifier='test.app')
        self.assertEqual(app['versions'][0]['buildVersion'], '262')
        old, _ = self.generate([newer], {'current.ipa': self.metadata('2.0.0', '320')})
        with self.assertRaisesRegex(ValueError, r"current\.ipa: Bundle ID mismatch; no verified replacement"):
            self.generate([newer], meta, previous=old, bundleIdentifier="test.app")

    def test_new_url_same_build_rebuilt_advances_and_prior_low_build_survives_timeout(self):
        first = self.release('nightly', '2026-12-16', ['first'], prerelease=True)
        second = self.release('nightly', '2026-12-16', ['second'], prerelease=True)
        first['assets'][0].update(digest='sha256:' + 'a' * 64, created_at='2026-12-16T01:00:00Z')
        second['assets'][0].update(digest='sha256:' + 'b' * 64, created_at='2026-12-17T01:00:00Z')
        low = self.release('old', '2026-12-15', ['low'])
        bad = self.release('ignored', '2026-12-17', ['invalid-os'])
        meta = {name: self.metadata('2.0.0', '320') for name in ('first.ipa', 'second.ipa')}
        meta['low.ipa'] = self.metadata('2.0.0', '262', min_os='14.0')
        meta['invalid-os.ipa'] = self.metadata('3.0.0', '400', min_os='iOS 14')
        old, _ = self.generate([first, low], meta)
        meta['low.ipa'] = TimeoutError('temporary')
        app, _ = self.generate([second, low, bad], meta, previous=old)
        self.assertTrue(app['downloadURL'].endswith('/second.ipa'))
        self.assertEqual([v['buildVersion'] for v in app['versions']], ['320', '262'])

    def test_known_dead_release_does_not_revive_from_the_cache(self):
        release = self.release('old', '2026-12-15', ['old'])
        meta = {'old.ipa': self.metadata('2.0.0', '262')}
        old, _ = self.generate([release], meta)
        mock_error = urllib.error.HTTPError(old['downloadURL'], 404, 'not found', {}, None)
        cfg = {'repo': 'test/app', 'name': 'Test', 'description': 'App', 'downloadUnavailable': 'HTTP 404 history'}
        with (patch.object(b, 'APPS', [cfg]), patch.object(b, 'get_releases', side_effect=mock_error) as discover,
              patch.object(b, 'load_previous', return_value={('test/app', 'test.app'): old})):
            source, _ = b.build(prev_path='previous.json')
        discover.assert_called_once_with('test/app', True)
        self.assertEqual(source['apps'][0]['downloadUnavailable'], 'HTTP 404 history')

    def test_previously_unavailable_needs_a_fresh_verified_package_to_recover(self):
        release = self.release('old', '2026-12-15', ['current'])
        metadata = self.metadata('2.0.0', '262')
        old, _ = self.generate([release], {'current.ipa': metadata})
        old['downloadUnavailable'] = 'known 404'
        app, _ = self.generate([release], {'current.ipa': TimeoutError('temporary')}, previous=old)
        self.assertEqual(app['downloadUnavailable'], 'known 404')
        app, _ = self.generate([release], {'current.ipa': metadata}, previous=old)
        self.assertNotIn('downloadUnavailable', app)

    def test_official_digest_failure_disqualifies_previously_published_url(self):
        cfg = next(app for app in b.APPS if app['name'] == 'AltStore')
        def asset(label):
            return {'version': label, 'minOSVersion': '17.4', 'size': 100,
                    'sha256': 'a' * 64, 'date': '2026-12-11T01:00:00Z',
                    'downloadURL': f'https://cdn.altstore.io/file/altstore/apps/altstore/{label.replace(".", "_")}.ipa'}
        first, other = asset('2.3.4'), asset('2.3.3')
        metadata = [self.metadata(label, build, cfg['bundleIdentifier'], '17.4')
                    for label, build in (('2.3.4', '76'), ('2.3.3', '75'))]
        feed = {'apps': [{'bundleIdentifier': cfg['bundleIdentifier'], 'versions': [first, other]}]}
        with patch.object(b, 'APPS', [cfg]), patch.object(b, 'fetch', return_value=(json.dumps(feed).encode(), {})):
            with patch.object(b, 'verify_catalog_ipa', side_effect=metadata):
                original = b.build()[0]['apps'][0]
            key = (cfg['repo'].casefold(), cfg['bundleIdentifier'].casefold())
            with (patch.object(b, 'load_previous', return_value={key: original}),
                  patch.object(b, 'verify_catalog_ipa', side_effect=[b.InvalidIPA('checksum mismatch'), metadata[1]]),
                  patch.object(b, 'probe_cached', return_value=metadata[0]) as unverified):
                new = b.build(prev_path='previous.json')[0]['apps'][0]
        self.assertEqual(new['downloadURL'], other['downloadURL'])
        unverified.assert_not_called()

    def test_one_old_url_with_a_failed_checksum_cannot_be_carried(self):
        cfg = next(app for app in b.APPS if app['name'] == 'One')
        url = 'https://yu9191.pages.dev/releases/2.2.0-30/One-unsigned.ipa'
        version = {'version': '2.2.0', 'buildVersion': '30', 'date': '2026-12-15T00:00:00Z',
                   'downloadURL': url, 'size': 4, 'sha256': '0' * 64}
        feed = {'apps': [{'bundleIdentifier': cfg['bundleIdentifier'], 'versions': [version]}]}
        prior = {'downloadURL': url, 'versions': [dict(version, minOSVersion='15.0')],
                 'bundleIdentifier': cfg['bundleIdentifier']}
        with (patch.object(b, 'APPS', [cfg]),
              patch.object(b, 'load_previous', return_value={(cfg['repo'].casefold(), cfg['bundleIdentifier']): prior}),
              patch.object(b, 'fetch', side_effect=[(json.dumps(feed).encode(), {}), (b'junk', {})]),
              self.assertRaisesRegex(ValueError, 'checksum or size; no verified replacement')):
            b.build(prev_path='previous.json')

    def test_shared_repo_history_is_isolated_across_build_outcomes(self):
        common = dict(repo='TeSt/App', asset=lambda _: True, developerName='Test', subtitle='Test',
                      description='Test', tintColor='#123456', category='books')
        first = dict(common, name='First', bundleIdentifier='test.first')
        second = dict(common, repo='test/APP', name='Second', bundleIdentifier='test.second', sourceGroup='music')
        first_record = self.release('stable', '2026-12-15', ['first'])
        second_record = self.release('alpha', '2026-12-16', ['second'])
        records = [first_record, second_record]
        metadata = {'first.ipa': self.metadata('1.0', '1', 'test.first'),
                    'second.ipa': self.metadata('2.0', '2', 'test.second')}

        def probe(url, *_args, **_kwargs):
            outcome = metadata[url.rsplit('/', 1)[-1]]
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        with (tempfile.TemporaryDirectory() as tmp, patch.object(b, 'APPS', [first, second]),
              patch.object(b, 'get_releases', return_value=records) as discover,
              patch.object(b, 'probe_cached', side_effect=probe)):
            path = Path(tmp) / 'apps.json'
            fresh, carried = b.build(refresh=True)
            self.assertEqual(carried, [])
            discover.assert_called_once_with(first['repo'], True)
            stable, alpha = fresh['apps']
            self.assertEqual((stable['bundleIdentifier'], alpha['bundleIdentifier']), ('test.first', 'test.second'))
            self.assertNotIn('sourceGroup', stable)
            self.assertEqual(alpha['sourceGroup'], 'music')
            stable['bundleIdentifier'] = 'TEST.FIRST'
            path.write_text(json.dumps(fresh), encoding='utf-8')
            self.assertEqual(set(b.load_previous(path)), {('test/app', 'test.first'), ('test/app', 'test.second')})

            metadata['first.ipa'] = TimeoutError('IPA probe')
            timed_out, carried = b.build(prev_path=path)
            self.assertEqual(carried, ['First'])
            self.assertEqual([a['downloadURL'] for a in timed_out['apps']], [stable['downloadURL'], alpha['downloadURL']])
            self.assertEqual(timed_out['apps'][0]['bundleIdentifier'], 'test.first')

            discover.reset_mock(side_effect=True)
            discover.side_effect = TimeoutError('release discovery')
            offline, carried = b.build(prev_path=path)
            discover.assert_called_once_with(first['repo'], False)
            self.assertEqual(offline['apps'], fresh['apps'])
            self.assertEqual(carried, ['First', 'Second'])

            path.write_text(json.dumps({'apps': [stable]}), encoding='utf-8')
            discover.side_effect = None
            discover.return_value = [first_record]
            only_first, carried = b.build(prev_path=path)
            self.assertEqual(only_first['apps'], timed_out['apps'][:1])
            self.assertEqual(carried, ['First'])

            first.pop('bundleIdentifier')
            discover.return_value = records
            discover.side_effect = TimeoutError('release discovery')
            path.write_text(json.dumps({'apps': [alpha]}), encoding='utf-8')
            only_second, carried = b.build(prev_path=path)
            self.assertEqual(only_second['apps'], [alpha])
            self.assertEqual(carried, ['Second'])

    def test_transient_loss_of_current_asset_does_not_roll_back(self):
        current = self.release('current', '2026-11-29', ['current'])
        old = self.release('old', '2026-11-30', ['old'])
        meta = {'current.ipa': self.metadata('3.0', '5'), 'old.ipa': self.metadata('2.9', '99')}
        previous, _ = self.generate([current, old], meta)
        meta['current.ipa'] = TimeoutError('temporary range failure')
        app, carried = self.generate([current, old], meta, previous=previous)
        self.assertEqual(app, previous)
        self.assertEqual(carried, ['Test'])


class SchemaTests(unittest.TestCase):
    def setUp(self):
        stable = {'version': '6.3.0', 'buildVersion': '6.3.99', 'buildNumber': '6.3.99', 'date': '2026-10-13',
                  'downloadURL': 'https://github.com/test/app/releases/download/v6.3.0/app.ipa', 'size': 100, 'minOSVersion': '15.0', 'releaseTag': 'v6.3.0'}
        beta = dict(stable, buildVersion='6.3.31', buildNumber='6.3.31', date='2026-10-09', releaseTag='v6.3.0-beta01',
                    downloadURL='https://github.com/test/app/releases/download/v6.3.0-beta01/app.ipa')
        app = {'name': 'Test', 'bundleIdentifier': 'test.app', 'developerName': 'Test', 'localizedDescription': 'Test app',
               'iconURL': 'https://github.com/test.png', 'tintColor': '#123456', 'category': 'books',
               'releaseChannels': [{'track': 'stable', 'releases': [stable]}, {'track': 'nightly', 'releases': [beta]}],
               'versions': [copy.deepcopy(stable), copy.deepcopy(beta)]}
        self.source = {'name': 'Test', 'identifier': 'test.source', 'apps': [app]}

    def test_current_source_valid(self):
        source = json.loads((Path(__file__).resolve().parents[1] / 'apps.json').read_text(encoding='utf-8'))
        self.assertEqual(v.validate(source, 9), [])

    def test_required_release_fields(self):
        for field in ['version', 'minOSVersion', 'downloadURL']:
            for value in [None, '', 3, [], {}]:
                with self.subTest(field=field, value=value):
                    source = copy.deepcopy(self.source)
                    source['apps'][0]['releaseChannels'][0]['releases'][0][field] = value
                    self.assertTrue(v.validate(source))

    def test_dates_urls_size_and_tracks(self):
        for field, value in [('date', '2026-02-30'), ('downloadURL', 'https://'), ('downloadURL', 'https://x@evil.example/a'),
                             ('downloadURL', 'http://github.com/a'), ('size', True), ('size', 0), ('size', '10')]:
            with self.subTest(field=field, value=value):
                source = copy.deepcopy(self.source)
                source['apps'][0]['versions'][0][field] = value
                self.assertTrue(v.validate(source))
        self.source['apps'][0]['releaseChannels'].append(copy.deepcopy(self.source['apps'][0]['releaseChannels'][0]))
        self.assertTrue(v.validate(self.source))

    def test_duplicate_classic_version_key_rejected_despite_distinct_digest_and_os(self):
        app = self.source['apps'][0]
        standard = dict(app['versions'][0], minOSVersion='17.4', assetDigest='sha256:'+'a'*64)
        legacy = dict(standard, minOSVersion='16.0', assetDigest='sha256:'+'b'*64,
                      downloadURL='https://example.com/legacy.ipa')
        self.assertNotEqual(v.identity(standard), v.identity(legacy))
        self.assertEqual(b.client_version_id(standard), v.client_version_id(legacy))
        app['versions'] = [standard, legacy]
        app['releaseChannels'] = [{'track': 'stable', 'releases': copy.deepcopy(app['versions'])}]
        errors = v.validate(self.source)
        self.assertTrue(any('duplicate flat version/build identity' in e for e in errors))
        self.assertTrue(any('duplicate channel version/build identity' in e for e in errors))
        for selected in (standard, legacy):
            app['versions'] = [selected]
            app['releaseChannels'][0]['releases'] = [copy.deepcopy(selected)]
            self.assertEqual(v.validate(self.source), [])
        # Omitted builds use the client's nil sentinel; real different builds
        # and distinct app IDs are independent.
        first = dict(standard); first.pop('buildVersion'); first.pop('buildNumber')
        second = dict(legacy); second.pop('buildVersion'); second.pop('buildNumber')
        app['versions'] = [first, second]
        app['releaseChannels'][0]['releases'] = copy.deepcopy(app['versions'])
        self.assertTrue(any('duplicate flat version/build identity' in e for e in v.validate(self.source)))

    def test_payload_mismatch(self):
        for field, value in [('size', 123), ('buildVersion', '999'), ('downloadURL', 'https://example.com/other.ipa')]:
            source = copy.deepcopy(self.source)
            source['apps'][0]['versions'][0][field] = value
            self.assertTrue(v.validate(source))

    def test_malformed_containers_fail_cleanly(self):
        for source in [None, [], {'apps': {}}, {'apps': [None]}, {'apps': [{'releaseChannels': [None], 'versions': [None]}]}]:
            self.assertTrue(v.validate(source))

    def test_stable_same_version_as_beta_no_badge(self):
        app = self.source['apps'][0]
        self.assertEqual(app['versions'][0]['version'], app['releaseChannels'][1]['releases'][0]['version'])
        self.assertNotEqual(b.release_identity(app['versions'][0]), b.release_identity(app['releaseChannels'][1]['releases'][0]))
        self.assertFalse(app.get('beta'))
        app['beta'] = True
        self.assertTrue(v.validate(self.source))

    def test_beta_first_gets_badge(self):
        app = self.source['apps'][0]
        beta = app['releaseChannels'][1]['releases'][0]
        beta['version'] = '6.4.0'
        app['versions'] = b.sort_versions([copy.deepcopy(r) for c in app['releaseChannels'] for r in c['releases']])
        app['beta'] = True
        self.assertEqual(v.validate(self.source), [])


if __name__ == '__main__':
    unittest.main()
