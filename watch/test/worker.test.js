// Offline tests for the upstream watcher: a stubbed fetch serves GitHub-shaped responses,
// so dispatch / throttle behaviour can be checked without a token or network.
//
//   cd watch && npm test          (node:test, no dependencies, Node 18+)

import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

import { catalogShard, check, checkTarget, runState } from "../src/index.js";

const ALTSTORE_FEED_CDN = "https://cdn.altstore.io/file/altstore/apps.json";
const CATALOG = {
  apps: [{
    name: "Example",
    releaseChannels: [{
      name: "stable",
      releases: [{
        releaseTag: "1.0.0",
        downloadURL: "https://github.com/acme/example/releases/download/1.0.0/Example.ipa",
      }],
    }],
  }],
};

const ago = (minutes) => new Date(Date.now() - minutes * 60000).toISOString();

function response(body) {
  return {
    ok: true,
    status: 200,
    async json() {
      return typeof body === "string" ? JSON.parse(body) : body;
    },
    async text() {
      return typeof body === "string" ? body : JSON.stringify(body);
    },
    headers: { get: () => null },
  };
}

function kv(initial = {}) {
  const store = new Map(Object.entries(initial));
  return {
    store,
    async get(key) {
      return store.has(key) ? store.get(key) : null;
    },
    async put(key, value) {
      store.set(key, value);
    },
  };
}

const target = {
  id: "altstore",
  repo: "laincat/AltStore",
  workflow: "update-source.yml",
  kind: "catalog",
  catalog: "https://github.com/laincat/AltStore/releases/download/latest/apps.json",
  freshness: { path: "apps.json", release: "latest" },
};

const run = (status, conclusion, createdMinutesAgo, updatedMinutesAgo = createdMinutesAgo) => ({
  status,
  conclusion,
  created_at: ago(createdMinutesAgo),
  updated_at: ago(updatedMinutesAgo),
});

// Serves the fixed set of endpoints a catalog check touches and records every call.
function serve({ upstreamTag = "1.0.0", runs = [], commitMinutesAgo, assetMinutesAgo, releaseAssets, files = {}, assets, extraReleases = [], extraHeads = {} } = {}) {
  const calls = [];
  globalThis.fetch = async (url, init = {}) => {
    const href = String(url);
    const method = init.method || "GET";
    calls.push({ href, method, body: init.body, headers: init.headers });
    if (href === target.catalog) return response(files.catalog || CATALOG);
    if (href === "https://yu9191.pages.dev/altsource.json") return response(files.one);
    if (href === ALTSTORE_FEED_CDN) return response(files.altstore);
    if (href.includes("/graphql")) {
      return response({
        data: {
          r0: {
            ...extraHeads,
            releases: {
              nodes: [...extraReleases, {
                tagName: upstreamTag,
                isDraft: false,
                releaseAssets: { nodes: assets || [{ name: "Example.ipa" }] },
              }],
            },
          },
        },
      });
    }
    if (href.includes("/actions/workflows/")) return response({ workflow_runs: runs });
    if (href.includes("/commits?path=apps.json")) {
      return response(commitMinutesAgo == null ? [] : [{ commit: { committer: { date: ago(commitMinutesAgo) } } }]);
    }
    if (href.includes("/releases/tags/latest")) {
      return response({
        assets: releaseAssets ?? (assetMinutesAgo == null
          ? []
          : [{ name: "apps.json", updated_at: ago(assetMinutesAgo) }]),
      });
    }
    if (href.endsWith("/dispatches")) return response({});
    throw new Error(`unexpected request ${method} ${href}`);
  };
  return calls;
}

const dispatches = (calls) => calls.filter((call) => call.method === "POST" && call.href.endsWith("/dispatches"));
const quiet = { log() {} };
const env = (state) => ({ STATE: state, GITHUB_TOKEN: "test-token" });

test.afterEach(() => {
  delete globalThis.fetch;
});

test("all targets use Worker-compatible redirect modes and reject authenticated redirects", async () => {
  let reject = false;
  globalThis.fetch = async (url, init) => {
    assert.ok(["manual", "follow"].includes(init.redirect));
    const host = new URL(url).hostname;
    if (host === "api.github.com") {
      assert.equal(init.redirect, "manual");
      assert.equal(init.headers.authorization, "Bearer test-token");
      if (reject) return { ok: false, status: 302 };
      return response({ workflow_runs: [run("completed", "success", 1)] });
    }
    assert.equal(init.redirect, "follow");
    assert.equal(init.headers.authorization, undefined);
    assert.ok(["github.com", "raw.githubusercontent.com"].includes(host));
    return response({ apps: [] });
  };
  const state = kv();
  const normal = await check(env(state), quiet);
  assert.deepEqual(normal.results.map(x => [x.target, x.error]),
    [["altstore", undefined], ["geoip", undefined], ["rules", undefined]]);
  reject = true;
  const redirected = await check(env(state), quiet);
  assert.ok(redirected.results.every(x => x.error?.startsWith("302 ")));
});

test("dispatches when an upstream tag moved", async () => {
  const state = kv();
  const calls = serve({ upstreamTag: "1.1.0", runs: [run("completed", "success", 5)] });
  const result = await checkTarget(target, env(state), quiet);

  assert.equal(result.dispatched, true);
  assert.equal(result.reason, "changed");
  assert.equal(dispatches(calls).length, 1);
  assert.equal(JSON.parse(dispatches(calls)[0].body).event_type, "upstream-release");
  assert.equal(JSON.parse(state.store.get("seen:altstore"))["acme/example"].length, 1);
});

test("finds unnumbered rolling IPAs and dispatches only once per asset", async () => {
  const state = kv();
  const calls = serve({ upstreamTag: "app-pre-release", assets: [{ name: "Example.ipa", digest: "sha256:new" }],
    extraReleases: [{ tagName: "linux-native-deps", releaseAssets: { nodes: [{ name: "linux.zip" }] } }] });
  assert.equal((await checkTarget(target, env(state), quiet)).dispatched, true);
  assert.equal((await checkTarget(target, env(state), quiet)).dispatched, false);
  assert.equal(dispatches(calls).length, 1);
});

test("notices same-tag replacement but not edits to release text", async () => {
  const state = kv();
  const make = (digest, updatedAt) => [{ name: "Example.ipa", digest, updatedAt }];
  serve({ assets: make("sha256:old", ago(100)) });
  assert.equal((await checkTarget(target, env(state), quiet)).dispatched, false);
  serve({ assets: make("sha256:old", ago(1)) });
  assert.equal((await checkTarget(target, env(state), quiet)).dispatched, false);
  serve({ assets: make("sha256:new", ago(0)) });
  assert.equal((await checkTarget(target, env(state), quiet)).dispatched, true);
  serve({ assets: [] });
  assert.equal((await checkTarget(target, env(state), quiet)).dispatched, false);
  serve({ assets: make("sha256:new", ago(0)) });
  assert.equal((await checkTarget(target, env(state), quiet)).dispatched, false);
});

test("does not authenticate the public catalog, its redirect, or the One feed", async () => {
  const files = { catalog: { apps: [...CATALOG.apps, { bundleIdentifier: "com.ios151.one",
    versions: [{ source: "https://yu9191.pages.dev/altsource.json", downloadURL: "https://yu9191.pages.dev/old.ipa" }] }] },
    one: { apps: [{ bundleIdentifier: "com.ios151.one", versions: [{ downloadURL: "https://yu9191.pages.dev/releases/2.3.0-30/One-unsigned.ipa", sha256: "abc" }] }] } };
  const calls = serve({ files });
  const result = await checkTarget(target, env(kv()), quiet);
  assert.equal(result.dispatched, true);
  assert.ok(calls.some(({ href }) => href.includes("yu9191.pages.dev")));
  for (const { href, headers } of calls) {
    if (new URL(href).hostname !== "api.github.com") assert.equal(headers.authorization, undefined);
  }
});

test("the same queued or failed dispatch gets only one early retry", async () => {
  for (const failed of [run("queued", null, 30), run("completed", "failure", 5)]) {
    const state = kv();
    const setup = { upstreamTag: "nightly", runs: [] };
    serve(setup);
    assert.equal((await checkTarget(target, env(state), quiet)).dispatched, true);
    state.store.set("sent:altstore", JSON.stringify({ at: ago(35), attempts: 1 }));
    serve({ ...setup, runs: [failed, run("completed", "success", 40)] });
    assert.equal((await checkTarget(target, env(state), quiet)).dispatched, true);
    assert.equal((await checkTarget(target, env(state), quiet)).dispatched, false);
  }
});

test("notifies on a same-digest move when the old asset is absent", async () => {
  const state = kv();
  const old = CATALOG.apps[0].releaseChannels[0].releases[0];
  const digest = "sha256:same";
  const catalog = { apps: [{ versions: [{ ...old, assetDigest: digest }] }] };
  serve({ files: { catalog }, assets: [{name: "Example.ipa", downloadUrl: old.downloadURL, digest}] });
  assert.equal((await checkTarget(target, env(state), quiet)).dispatched, false);
  serve({ files: { catalog }, assets: [{name: "Moved.ipa", downloadUrl: old.downloadURL.replace("Example.ipa", "Moved.ipa"), digest}] });
  assert.equal((await checkTarget(target, env(state), quiet)).dispatched, true);
  assert.equal((await checkTarget(target, env(state), quiet)).dispatched, false);
});

test("watches the AltStore Classic feed even before switching its published URL", async () => {
  const old = { releaseTag: "v2.3", downloadURL: "https://github.com/altstoreio/AltStore/releases/download/v2.3/Classic.ipa" };
  const files = { catalog: { apps: [{ bundleIdentifier: "com.rileytestut.AltStore", versions: [old] }] },
    altstore: { apps: [{ bundleIdentifier: "com.rileytestut.AltStore.Beta", versions: [] },
      { bundleIdentifier: "com.rileytestut.AltStore", version: "1.6.3", versions: [
        { downloadURL: "https://cdn.altstore.io/file/altstore/apps/altstore/2_3_4.ipa", sha256: "a" },
      ] }] } };
  const state = kv();
  const calls = serve({ files });
  assert.equal((await checkTarget(target, env(state), quiet)).reason, "changed");
  assert.equal((await checkTarget(target, env(state), quiet)).dispatched, false);
  assert.equal(dispatches(calls).length, 1);
  assert.equal(calls.find(c => c.href === ALTSTORE_FEED_CDN).headers.authorization, undefined);
});

test("detects a digestless Delta update without mixing the official applications", async () => {
  const asset = (app, version, age) => ({
    downloadURL: `https://cdn.altstore.io/file/altstore/apps/${app}/${version}.ipa`, date: ago(age),
  });
  const altstore = asset("altstore", "2_3_4", 5);
  const delta = asset("delta", "2_0_1", 120);
  const historical = asset("delta", "1_6_3", 240);
  const deltaNext = asset("delta", "2_0_2", 30);
  const altstoreID = "com.rileytestut.AltStore";
  const deltaID = "com.rileytestut.Delta";
  const app = (bundleIdentifier, versions) => ({ bundleIdentifier, versions });
  const catalog = { apps: [app(altstoreID, [altstore]), app(deltaID, [delta])] };
  const probe = (state, deltaVersions) => {
    const altstoreFeed = { apps: [app(altstoreID, [altstore]), app(deltaID, deltaVersions),
      app(`${deltaID}.Beta`, [asset("delta", "9_0_0", 1)])] };
    const calls = serve({ files: { catalog, altstore: altstoreFeed }, runs: [run("completed", "success", 5)] });
    return { calls, result: checkTarget(target, env(state), quiet) };
  };
  const state = kv();
  const initial = probe(state, [delta]);
  assert.equal((await initial.result).dispatched, false);
  const malformed = probe(state, [delta, historical, asset("delta", "1_7_1", 10), asset("altstore", "9_0_0", 1),
    { ...deltaNext, downloadURL: deltaNext.downloadURL.replace("cdn.altstore.io", "cdn-altstore.io") }]);
  assert.equal((await malformed.result).dispatched, false);
  const changed = probe(state, [deltaNext, delta, historical]);
  assert.equal((await changed.result).reason, "changed");
  assert.equal(dispatches(changed.calls).length, 1);
  assert.equal(changed.calls.filter(({ href }) => href === ALTSTORE_FEED_CDN).length, 1);
  assert.equal(changed.calls.find(({ href }) => href === ALTSTORE_FEED_CDN).headers.authorization, undefined);
  assert.equal((await probe(state, [deltaNext, delta]).result).dispatched, false);
  assert.equal((await probe(kv(), [deltaNext, delta]).result).dispatched, true);
});

test("queries both current tags for same-repository apps in one request", async () => {
  const prefix = "https://github.com/acme/example/releases/";
  const version = (releaseTag, digest, age) => ({ releaseTag, assetDigest: digest,
    source: `${prefix}tag/${releaseTag}`, downloadURL: `${prefix}download/${releaseTag}/Example.ipa`, date: ago(age) });
  const alpha = version("alpha", "sha256:old-alpha", 180);
  const stable = version("3.3.1", "sha256:stable", 60);
  const stableCompat = version("3.0.0", "sha256:compat", 300);
  const release = (version, digest, age) => ({ tagName: version.releaseTag, releaseAssets: { nodes: [
    { name: "Example.ipa", downloadUrl: version.downloadURL, digest, createdAt: ago(age) },
  ] } });
  const calls = serve({ files: { catalog: { apps: [{ versions: [stable, stableCompat] }, { versions: [alpha] }] } },
    assets: [], extraHeads: { head0: release(stable, stable.assetDigest, 60), head1: release(alpha, "sha256:new-alpha", 90) } });
  assert.equal((await checkTarget(target, env(kv()), quiet)).dispatched, true);
  const queries = calls.filter(({ href }) => href.includes("/graphql"));
  assert.equal(queries.length, 1);
  const { query } = JSON.parse(queries[0].body);
  assert.match(query, /head0: release\(tagName: "3\.3\.1"\)/);
  assert.match(query, /head1: release\(tagName: "alpha"\)/);
  assert.doesNotMatch(query, /3\.0\.0/);
});

test("does not dispatch while a run is genuinely in progress", async () => {
  const state = kv();
  const calls = serve({ upstreamTag: "1.1.0", runs: [run("in_progress", null, 2)] });
  const result = await checkTarget(target, env(state), quiet);

  assert.equal(result.dispatched, false);
  assert.equal(result.busy, true);
  assert.equal(dispatches(calls).length, 0);
});

test("retries when the queued run never started", async () => {
  const state = kv();
  // The 2026-12-07 outage: queued for hours with no jobs, nothing running.
  const calls = serve({ upstreamTag: "1.1.0", runs: [run("queued", null, 300)] });
  const result = await checkTarget(target, env(state), quiet);

  assert.equal(result.dispatched, true);
  assert.equal(result.reason, "stuck-run");
  assert.equal(dispatches(calls).length, 1);
});

test("still waits on a freshly queued run", async () => {
  const state = kv();
  const calls = serve({ upstreamTag: "1.1.0", runs: [run("queued", null, 1)] });
  const result = await checkTarget(target, env(state), quiet);

  assert.equal(result.dispatched, false);
  assert.equal(result.busy, true);
  assert.equal(dispatches(calls).length, 0);
});

test("nudges a source that stopped moving even with nothing new upstream", async () => {
  const state = kv({ "seen:altstore": "{}" });
  const calls = serve({
    upstreamTag: "1.0.0",
    runs: [run("completed", "success", 300, 300)],
    commitMinutesAgo: 300,
    assetMinutesAgo: 300,
  });
  const result = await checkTarget(target, env(state), quiet);

  assert.equal(result.dispatched, true);
  assert.equal(result.reason, "stale");
  assert.ok(result.stale >= 90);
  assert.equal(result.backoff, 90);
  assert.equal(dispatches(calls).length, 1);
  assert.equal(JSON.parse(state.store.get("nudge:altstore")).streak, 1);
});

test("leaves a freshly refreshed source alone", async () => {
  const state = kv({ "seen:altstore": "{}" });
  // The source file is old, but a successful run 3 minutes ago re-read upstream.
  const calls = serve({
    upstreamTag: "1.0.0",
    runs: [run("completed", "success", 3)],
    commitMinutesAgo: 600,
    assetMinutesAgo: 600,
  });
  const result = await checkTarget(target, env(state), quiet);

  assert.equal(result.dispatched, false);
  assert.equal(dispatches(calls).length, 0);
  assert.equal(state.store.get("nudge:altstore"), undefined);
});

test("a fresh attachment from any of the six splits counts toward catalog freshness", async () => {
  const names = ["apps.json", ...["acg", "games", "other", "video", "music", "social"].map((group) => `apps-${group}.json`)];
  const calls = serve({
    runs: [run("completed", "success", 300)],
    commitMinutesAgo: 300,
    releaseAssets: names.map((name) => ({ name, updated_at: ago(name === "apps-social.json" ? 3 : 300) })),
  });
  const result = await checkTarget(target, env(kv({ "seen:altstore": "{}" })), quiet);

  assert.equal(result.stale, 3);
  assert.equal(result.dispatched, false);
  assert.equal(calls.filter(({ href }) => href.includes("/releases/tags/latest")).length, 1);
  assert.deepEqual(calls.filter(({ href }) => href.startsWith("https://github.com/")).map(({ href }) => href), [target.catalog]);
  assert.equal(dispatches(calls).length, 0);
});

const RULE_URL = "https://ruleset.skk.moe/List/ip/ai.conf";
const ANOTHER_RULE = "https://example.com/another.conf";
const measuredTag = '"c995e6f45b82f3025a770b24e2b636c7"';
const measuredIdentity = { etag: measuredTag, "content-length": "31282", vary: "accept-encoding" };
const measuredGzip = { etag: `W/${measuredTag}`, "content-encoding": "gzip", vary: "accept-encoding" };
const ruleTarget = {
  id: "rules", kind: "probe", repo: "laincat/Rules", workflow: "gen-rulesets.yml",
  listing: "https://raw.githubusercontent.com/laincat/Rules/main/source-status.json",
};

async function checkRules(state, measured, { busy = false, extra, target = ruleTarget } = {}) {
  const calls = [];
  globalThis.fetch = async (href, init = {}) => {
    calls.push({ href, method: init.method });
    if (href === target.listing) return response(extra ? [RULE_URL, ANOTHER_RULE] : [RULE_URL]);
    if ([RULE_URL, ANOTHER_RULE].includes(href)) {
      assert.equal(init.method, "HEAD");
      assert.equal(init.headers["accept-encoding"], "identity");
      const observed = href === RULE_URL ? measured : extra;
      if (observed instanceof Error) throw observed;
      return { ok: true, headers: new Headers(observed) };
    }
    if (href.includes(`/repos/${target.repo}/actions/workflows/`)) {
      return response({ workflow_runs: [busy ? run("in_progress", null, 1) : run("completed", "success", 1)] });
    }
    assert.equal(href, `https://api.github.com/repos/${target.repo}/dispatches`);
    assert.equal(init.method, "POST");
    return response({});
  };
  const result = await checkTarget(target, env(state), quiet);
  assert.equal(calls.length, (extra ? 4 : 3) + dispatches(calls).length);
  return { ...result, dispatches: dispatches(calls).length };
}

const seenRule = (value) => kv({ "seen:rules": JSON.stringify({ [RULE_URL]: value }) });

test("Rules ignores measured gzip and identity variants of the same entity in old KV", async () => {
  for (const legacy of [measuredGzip.etag, `${measuredTag}|31282`]) {
    const state = seenRule(legacy);
    const observed = [];
    for (const headers of [measuredGzip, measuredIdentity, measuredGzip, measuredGzip,
      { ...measuredIdentity, "content-length": "31800" }]) {
      observed.push((await checkRules(state, headers)).dispatches);
    }
    assert.deepEqual(observed, [0, 0, 0, 0, 0]);
    assert.equal(JSON.parse(state.store.get("seen:rules"))[RULE_URL], legacy);
  }
});

test("Rules retries a genuinely changed ETag after busy and dispatches it once", async () => {
  const state = seenRule(`${measuredTag}|31282`);
  const changed = { ...measuredGzip, etag: 'W/"changed|opaque"' };
  const busy = await checkRules(state, changed, { busy: true });
  assert.deepEqual(busy.pending, [RULE_URL]);
  assert.equal(busy.busy, true);
  assert.equal(busy.dispatches, 0);
  assert.equal(JSON.parse(state.store.get("seen:rules"))[RULE_URL], `${measuredTag}|31282`);
  assert.equal((await checkRules(state, changed)).dispatches, 1);
  assert.equal((await checkRules(state, { etag: '"changed|opaque"', "content-length": "31282" })).dispatches, 0);
});

test("Rules preserves a good validator across invalid headers and failures on another dispatch", async () => {
  const state = kv({ "seen:rules": JSON.stringify({ [RULE_URL]: measuredGzip.etag, [ANOTHER_RULE]: '"previous"' }) });
  assert.equal((await checkRules(state, { etag: "invalid" }, { extra: { etag: '"previous"' } })).dispatches, 0);
  assert.equal((await checkRules(state, new Error("HEAD timeout"), { extra: { etag: '"new"' } })).dispatches, 1);
  assert.equal(JSON.parse(state.store.get("seen:rules"))[RULE_URL], measuredGzip.etag);
  assert.equal((await checkRules(state, measuredIdentity, { extra: { etag: '"new"' } })).dispatches, 0);
  assert.equal((await checkRules(state, { etag: '"later"' }, { extra: { etag: '"new"' } })).dispatches, 1);
});

test("Rules can establish its first good observation and use comparable fallback validators", async () => {
  const state = seenRule(null);
  const lm = "Thu, 17 Dec 2026 12:00:00 GMT";
  const newer = "Fri, 18 Dec 2026 12:00:00 GMT";
  assert.equal((await checkRules(state, { "content-encoding": "gzip", "content-length": "100" })).dispatches, 0);
  assert.equal((await checkRules(state, { "last-modified": lm, "content-length": "100" })).dispatches, 0);
  assert.equal((await checkRules(state, { "last-modified": newer })).dispatches, 1);
  assert.equal((await checkRules(state, { "last-modified": newer })).dispatches, 0);
  const lengthOnly = seenRule("100");
  assert.equal((await checkRules(lengthOnly, { "content-encoding": "gzip", "content-length": "80" })).dispatches, 0);
  assert.equal((await checkRules(lengthOnly, { "content-length": "120" })).dispatches, 1);
  assert.equal((await checkRules(lengthOnly, { "content-length": "120" })).dispatches, 0);
});

test("Rules learns fallback validators after the set of response headers changes", async () => {
  const dateA = "Thu, 17 Dec 2026 10:00:00 GMT";
  const dateB = "Fri, 18 Dec 2026 10:00:00 GMT";
  const dated = (date) => ({ "last-modified": date, "content-length": "31282" });
  const short = { "content-length": "209" };
  const long = { "content-length": "215" };
  const variants = [
    { previous: measuredGzip.etag, heads: [dated(dateA), dated(dateA), dated(dateB), dated(dateB)], want: [0, 0, 1, 0] },
    { previous: "31282", heads: [dated(dateA), dated(dateB), dated(dateB)], want: [0, 1, 0] },
    { previous: dateA, heads: [short, long, long], want: [0, 1, 0] },
    // Do not use the length from a legacy ETag as an identity fallback.
    { previous: `${measuredGzip.etag}|123`, heads: [short, long, long], want: [0, 1, 0] },
  ];
  const results = [];
  for (const { previous, heads } of variants) {
    const state = seenRule(previous);
    const sent = [];
    for (const headers of heads) sent.push((await checkRules(state, headers)).dispatches);
    results.push(sent);
  }
  assert.deepEqual(results, variants.map(({ want }) => want));
});

test("Rules keeps the old ETag across fallback, mixed URLs and a busy retry", async () => {
  const state = kv({ "seen:rules": JSON.stringify({ [RULE_URL]: measuredGzip.etag, [ANOTHER_RULE]: '"old"' }) });
  const fallback = { "last-modified": "Thu, 17 Dec 2026 10:00:00 GMT", "content-length": "31282" };
  const first = await checkRules(state, fallback, { extra: { etag: '"new"' } });
  assert.deepEqual(first.pending, [ANOTHER_RULE]);
  assert.equal(first.dispatches, 1);
  const known = JSON.parse(state.store.get("seen:rules"))[RULE_URL];
  assert.ok(known.startsWith(`${measuredTag}|`));
  assert.equal((await checkRules(state, measuredIdentity, { extra: { etag: '"new"' } })).dispatches, 0);
  const changed = { ...fallback, etag: '"replacement"' };
  const busy = await checkRules(state, changed, { busy: true, extra: { etag: '"new"' } });
  assert.deepEqual(busy.pending, [RULE_URL]);
  assert.equal(busy.dispatches, 0);
  assert.equal(JSON.parse(state.store.get("seen:rules"))[RULE_URL], known);
  assert.equal((await checkRules(state, changed, { extra: { etag: '"new"' } })).dispatches, 1);
  assert.equal((await checkRules(state, changed, { extra: { etag: '"new"' } })).dispatches, 0);
});

test("GeoIP keeps legacy validator comparison and request counts", async () => {
  const geoip = { ...ruleTarget, id: "geoip", repo: "laincat/GeoIP", workflow: "build.yml" };
  const state = kv({ "seen:geoip": JSON.stringify({ [RULE_URL]: measuredGzip.etag }) });
  const options = { target: geoip };
  assert.equal((await checkRules(state, measuredGzip, options)).dispatches, 0);
  assert.equal((await checkRules(state, measuredIdentity, options)).dispatches, 1);
  assert.equal((await checkRules(state, measuredIdentity, options)).dispatches, 0);
});

const staleCases = [[10, false], [12, false], [10, true], [12, true]];
for (const [geoIPCount, fallback] of staleCases) test(
  `three stale targets fit the budget with ${geoIPCount} + 12 probes${fallback ? " and freshness fallback" : ""}`, async (t) => {
  const catalog = JSON.parse(readFileSync(new URL("../../apps.json", import.meta.url), "utf8"));
  const probeURLs = Array.from({ length: 12 }, (_, index) => `https://feeds.example/${index}`);
  const avplayIPA = "https://dl.javrocket.top/v2.3.3/AvPlay-2.3.3.ipa";
  const calls = [];
  globalThis.fetch = async (url, init) => {
    const href = String(url);
    calls.push({ href, method: init.method });
    if (href === target.catalog) return response(catalog);
    if (href === "https://api.github.com/graphql") {
      const query = JSON.parse(init.body).query;
      const aliases = [...query.matchAll(/(r\d+): repository\(/g)];
      assert.ok(aliases.length > 0 && aliases.length <= 12);
      const data = Object.fromEntries(aliases.map(([, alias]) => [alias, { releases: { nodes: [] } }]));
      if (query.includes("catalogFreshness:")) {
        assert.ok(query.includes('history(first: 1, path: "apps.json")'));
        assert.ok(query.includes('release(tagName: "latest")'));
        if (fallback) return response({ data, errors: [{ path: ["catalogFreshness", "release"] }] });
        data.catalogFreshness = {
          defaultBranchRef: { target: { history: { nodes: [{ committedDate: ago(150) }] } } },
          release: { releaseAssets: { nodes: [{ updatedAt: ago(149) }], pageInfo: { hasNextPage: false } } },
        };
      }
      return response({ data });
    }
    if ([ALTSTORE_FEED_CDN, "https://yu9191.pages.dev/altsource.json"].includes(href)) return response({ apps: [] });
    if (href === "https://javrocket.top") return response(`当前版本：2.3.3 <a href="${avplayIPA}">AvPlay</a>`);
    if (href === avplayIPA || probeURLs.includes(href)) {
      assert.equal(init.method, "HEAD");
      return response("");
    }
    if (href.startsWith("https://raw.githubusercontent.com/laincat/GeoIP/")) return response(probeURLs.slice(0, geoIPCount));
    if (href.startsWith("https://raw.githubusercontent.com/laincat/Rules/")) return response(probeURLs);
    if (href.includes("/actions/workflows/")) return response({ workflow_runs: [run("completed", "success", 300)] });
    if (href.includes("/commits?path=apps.json")) return response([]);
    if (href.endsWith("/releases/tags/latest")) return response({ assets: [] });
    if (href.endsWith("/dispatches")) return response({});
    throw new Error(`unexpected request ${href}`);
  };
  const state = kv({
    "seen:altstore": JSON.stringify({ "https://javrocket.top": [avplayIPA] }),
    "seen:geoip": "{}",
    "seen:rules": "{}",
  });
  const result = await check(env(state), quiet);

  assert.deepEqual(result.results.map(({ target, reason }) => [target, reason]),
    [["altstore", "stale"], ["geoip", "stale"], ["rules", "stale"]]);
  assert.equal(dispatches(calls).length, 3);
  assert.ok(calls.filter(({ href }) => href === "https://api.github.com/graphql").length > 1);
  assert.equal(calls.filter(({ method }) => method === "HEAD").length, 13 + geoIPCount);
  assert.equal(result.total, calls.length);
  assert.ok(result.total <= 50, `${result.total} HTTP requests exceed the free-tier limit`);
  assert.equal(calls.filter(({ href }) => href === ALTSTORE_FEED_CDN).length, 1);
  const batchCount = calls.filter(({ href }) => href === "https://api.github.com/graphql").length;
  assert.ok(batchCount <= 10);
  assert.equal(result.total, 25 + batchCount + geoIPCount + (fallback ? 2 : 0));
  assert.equal(result.results[0].stale, fallback ? 300 : 149);
  assert.equal(calls.filter(({ href }) => href === target.catalog).length, 1);
  assert.equal(calls.filter(({ href }) => href.includes("/releases/tags/latest")).length, fallback ? 1 : 0);
  // Public readback found one remaining hop to GitHub's catalog asset.
  const actual = result.total + 1;
  assert.ok(actual <= 50);
  t.diagnostic(`${actual}/50 including the measured redirect with ${geoIPCount} + 12 probes`);
});

test("catalog shard rotation covers large catalogs within a fixed 10-batch budget", () => {
  for (const size of [1, 120, 121, 134, 240, 241, 500, 1000]) {
    const repos = Array.from({ length: size }, (_, i) => "owner/repo-" + i);
    const count = Math.ceil(size / 120);
    const seen = new Set();
    for (let i = 0; i < count; i++) {
      const shard = catalogShard(repos, i * 300000);
      assert.ok(shard.length <= 120);
      assert.deepEqual(shard, catalogShard([...repos].reverse(), i * 300000));
      for (const repo of shard) { assert.ok(!seen.has(repo)); seen.add(repo); }
    }
    assert.equal(seen.size, size);
  }
});

test("overlapping Worker invocations count only their own requests", async () => {
  globalThis.fetch = async (url) => {
    await new Promise(resolve => setImmediate(resolve));
    if (url === target.catalog) return response({ apps: [] });
    if (url.startsWith("https://raw.githubusercontent.com/")) return response("{}");
    if (url.includes("/actions/workflows/")) return response({ workflow_runs: [] });
    throw new Error(`unexpected request ${url}`);
  };
  const parallel = await Promise.all([check(env(kv()), quiet), check(env(kv()), quiet)]);
  for (const result of parallel) {
    assert.deepEqual(result.results.map(item => [item.subrequests, item.error]),
      [[2, undefined], [2, undefined], [2, undefined]]);
    assert.equal(result.total, 6);
  }
});

test("backs off repeated nudges", async () => {
  const base = {
    upstreamTag: "1.0.0",
    runs: [run("completed", "success", 150, 150)],
    commitMinutesAgo: 150,
    assetMinutesAgo: 150,
  };

  // Second nudge fires too soon for the 120 minute step: stay quiet.
  const early = kv({
    "seen:altstore": "{}",
    "nudge:altstore": JSON.stringify({ at: ago(5), streak: 1 }),
  });
  const earlyCalls = serve(base);
  const earlyResult = await checkTarget(target, env(early), quiet);
  assert.equal(earlyResult.dispatched, false);
  assert.equal(earlyResult.backoff, 120);
  assert.equal(dispatches(earlyCalls).length, 0);

  // Same state two hundred minutes later: nudge again, ladder moves to step 2.
  const late = kv({
    "seen:altstore": "{}",
    "nudge:altstore": JSON.stringify({ at: ago(200), streak: 1 }),
  });
  const lateCalls = serve(base);
  const lateResult = await checkTarget(target, env(late), quiet);
  assert.equal(lateResult.dispatched, true);
  assert.equal(lateResult.backoff, 120);
  assert.equal(JSON.parse(late.store.get("nudge:altstore")).streak, 2);
  assert.equal(dispatches(lateCalls).length, 1);
});

test("a real change resets the nudge ladder", async () => {
  const state = kv({
    "nudge:altstore": JSON.stringify({ at: ago(400), streak: 3 }),
  });
  serve({ upstreamTag: "1.1.0", runs: [run("completed", "success", 30)] });
  const result = await checkTarget(target, env(state), quiet);

  assert.equal(result.dispatched, true);
  assert.equal(JSON.parse(state.store.get("nudge:altstore")).streak, 0);
});

test("runState separates a stuck queue from real work", () => {
  assert.deepEqual(runState([run("queued", null, 200)]).stuck, true);
  assert.deepEqual(runState([run("queued", null, 200)]).busy, false);
  assert.deepEqual(runState([run("queued", null, 200), run("in_progress", null, 100)]).stuck, false);
  assert.deepEqual(runState([run("queued", null, 200), run("in_progress", null, 100)]).busy, true);
  assert.deepEqual(runState([run("completed", "success", 200)]).busy, false);
  assert.deepEqual(runState([]).stuck, false);
});
