import hashlib
import io
import plistlib
import sys
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import build_source as b
import ipa_radar as r


def asset(name, repo='owner/repo', tag='v1', **kwargs):
    return {'name':name,'browser_download_url':f'https://github.com/{repo}/releases/download/{tag}/{name}',
            'size':100,'state':'uploaded','id':123,'digest':'sha256:'+'a'*64,**kwargs}


class RadarTests(unittest.TestCase):
    def test_direct_release_and_user_sources(self):
        a=asset('App.ipa')['browser_download_url']
        self.assertEqual(r.release_location(a),('github.com','owner/repo','v1','App.ipa'))
        for bad in (a+'?x=1',a.replace('github.com','github.com.evil.invalid'),a.replace('App.ipa','TV-tvOS.ipa'),a.replace('App.ipa','App.tipa'),a.replace('App.ipa','%2e%2e%2fApp.ipa')):
            self.assertIsNone(r.release_location(bad))
        codeberg='https://codeberg.org/ltchipotle/LemoNX.Binaries/releases/download/v1/LemoNX.ipa'
        raw='https://raw.githubusercontent.com/mikevillarroel/mikebuilds-source/main/releases/BuildBox-2.3.0.ipa'
        self.assertIsNotNone(r.safe_source_asset('lemonx',codeberg)); self.assertIsNone(r.safe_source_asset('altgallery',codeberg))
        self.assertIsNotNone(r.safe_source_asset('mikebuilds',raw)); self.assertIsNone(r.safe_source_asset('altgallery',raw))
        self.assertIsNone(r.safe_source_asset('mikebuilds',a))

    def test_release_selection_does_not_confuse_tv_and_phone_or_draft(self):
        tv=asset('ArmSX1-tvOS-unsigned.ipa'); phone=asset('ArmSX1-unsigned.ipa'); variant=asset('Other.ipa')
        release={'tag_name':'v1','published_at':'2027-01-01','assets':[tv,phone,variant]}
        draft=dict(release,draft=True); onlytv=dict(release,assets=[tv]); wrong=asset('Wrong.ipa',repo='other/owner')
        result=r.release_candidates('owner/repo',[draft,onlytv,dict(release,assets=[wrong]),release])
        self.assertEqual([a['name'] for _,a,_ in result],[phone['name'],variant['name']]);self.assertEqual(result[0][2],2)

    def test_strict_plist_affirmative_platform(self):
        def make(fields):
            data=io.BytesIO()
            pl={'CFBundleIdentifier':'test.app','CFBundleShortVersionString':'1.0','CFBundleVersion':'1','MinimumOSVersion':'16.0',**fields}
            with zipfile.ZipFile(data,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('Payload/Test.app/Info.plist',plistlib.dumps(pl))
            return data.getvalue()
        for fields,ok in (({'CFBundleSupportedPlatforms':['iPhoneOS'],'UIDeviceFamily':[1,2]},True),({'DTPlatformName':'iphoneos'},True),({},False),({'CFBundleSupportedPlatforms':['AppleTVOS']},False),({'CFBundleSupportedPlatforms':['iPhoneOS'],'UIDeviceFamily':[3]},False)):
            raw=make(fields); bounded=lambda s,e:raw[s:e+1]
            if ok:self.assertEqual(b.probe_ipa_metadata(len(raw),bounded,require_ios_platform=True)['bundleIdentifier'],'test.app')
            else:
                with self.assertRaises(b.InvalidIPA):b.probe_ipa_metadata(len(raw),bounded,require_ios_platform=True)

    def test_review_checks_digest_size_manifest_and_bundle(self):
        row={'url':'https://github.com/owner/repo/releases/download/v1/App.ipa','size':100,'digest':'sha256:'+'a'*64,'declaredBundle':'test.app','declaredVersion':'1.0'}
        meta={'bundleIdentifier':'test.app','version':'1.0','buildVersion':'1','minOSVersion':'16.0','size':100}
        def full(*a):return meta
        def range_(*a):return meta
        self.assertEqual(r.review(row,[100],set(),full=full,metadata=range_)['status'],'digest_verified')
        self.assertEqual(r.review(row,[0],set(),full=full,metadata=range_)['status'],'metadata_verified')
        self.assertEqual(r.review(row,[100],{'test.app'},full=full,metadata=range_)['status'],'bundle_conflict')
        self.assertEqual(r.review(dict(row,declaredBundle='different'),[100],set(),full=full,metadata=range_)['status'],'rejected')
        self.assertEqual(r.review(dict(row,declaredDigest='b'*64),[100],set(),full=full,metadata=range_)['status'],'rejected')
        self.assertEqual(r.review(dict(row,declaredSize=101),[100],set(),full=full,metadata=range_)['status'],'rejected')
        def fail(*a):raise b.InvalidIPA('hash mismatch')
        self.assertEqual(r.review(row,[100],set(),full=fail,metadata=range_)['status'],'rejected')

    def test_raw_author_asset_is_pinned_and_verified_by_blob(self):
        row={'source':'mikebuilds','host':'raw.githubusercontent.com','repo':'mikevillarroel/mikebuilds-source',
             'name':'BuildBox-2.3.0.ipa','url':'https://raw.githubusercontent.com/mikevillarroel/mikebuilds-source/main/releases/BuildBox-2.3.0.ipa','declaredSize':100}
        def api(url,timeout=18):
            if '/branches/' in url:return {'commit':{'sha':'a'*40,'commit':{'tree':{'sha':'b'*40}}}}
            return {'tree':[{'path':'releases/BuildBox-2.3.0.ipa','type':'blob','mode':'100644','sha':'c'*40,'size':100}]}
        pinned=r.pin_author_raw(row,api)
        self.assertIn('/'+'a'*40+'/',pinned['url']);self.assertEqual(pinned['gitBlob'],'c'*40)
        meta={'bundleIdentifier':'test.app','version':'1.0','buildVersion':'1','minOSVersion':'16.0','size':100}
        reviewed=r.review(pinned,[100],set(),full_blob=lambda *a:(meta,'d'*64))
        self.assertEqual(reviewed['status'],'blob_verified');self.assertTrue(reviewed['gitBlobChecked']);self.assertFalse(reviewed['digestChecked']);self.assertEqual(reviewed['sha256'],'d'*64)
        with self.assertRaises(ValueError):r.pin_author_raw(dict(row,url='https://raw.githubusercontent.com/other/repo/main/releases/BuildBox-2.3.0.ipa'),api)

    def test_discovery_never_mutates_official_catalog_and_surfaces_source_error(self):
        original=(r.ROOT/'apps.json').read_bytes()
        phone=asset('App.ipa',repo='radar-fixture/reader')
        metadata={'full_name':'radar-fixture/reader','stargazers_count':55,'pushed_at':'2027-01-02T00:00:00Z','license':{'spdx_id':'MIT'}}
        def api(url,timeout=18):
            if '/search/' in url:return {'items':[metadata]}
            if '/releases?' in url:return [{'tag_name':'v1','published_at':'2027-01-02','assets':[phone]}]
            return metadata
        def feed(url):
            if 'codeberg' in url:raise TimeoutError('fixture')
            return {'apps':[]}
        def reviewed(row,budget,bundles):return dict(row,status='metadata_verified',bundleIdentifier='radar.fixture',version='1',buildVersion='1')
        with patch.object(r,'review',side_effect=reviewed):out=r.discover(1,{},api=api,read_feed=feed)
        self.assertEqual(out['sources']['lemonx']['status'],'pending');self.assertEqual(out['reviewedRepos'],1)
        self.assertEqual(out['candidateRepos'],len(out['candidateQueue']))
        self.assertEqual(out['candidateQueue'][0]['repo'],'radar-fixture/reader')
        self.assertEqual(out['candidateQueue'][0]['evidence'],['github-search'])
        self.assertEqual(out['results'][0]['status'],'metadata_verified');self.assertEqual((r.ROOT/'apps.json').read_bytes(),original)
        self.assertIn('仅候选',r.summary(out))

if __name__=='__main__':unittest.main()
