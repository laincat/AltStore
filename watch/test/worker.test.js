// Offline tests for the upstream watcher: a stubbed fetch serves GitHub-shaped responses,
// so dispatch / throttle behaviour can be checked without a token or network.
//
//   cd watch && npm test          (node:test, no dependencies, Node 18+)

import test from "node:test";
import assert from "node:assert/strict";

import { checkTarget, runState } from "../src/index.js";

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
  catalog: "https://github.com/laincat/AltStore/releases/latest/download/apps.json",
  freshness: { path: "apps.json", release: "latest" },
};

const run = (status, conclusion, createdMinutesAgo, updatedMinutesAgo = createdMinutesAgo) => ({
  status,
  conclusion,
  created_at: ago(createdMinutesAgo),
  updated_at: ago(updatedMinutesAgo),
});

// Serves the fixed set of endpoints a catalog check touches and records every call.
function serve({ upstreamTag = "1.0.0", runs = [], commitMinutesAgo, assetMinutesAgo, files = {} } = {}) {
  const calls = [];
  globalThis.fetch = async (url, init = {}) => {
    const href = String(url);
    const method = init.method || "GET";
    calls.push({ href, method, body: init.body });
    if (href.includes("releases/latest/download/apps.json")) return response(files.catalog || CATALOG);
    if (href.includes("/graphql")) {
      return response({
        data: {
          r0: {
            releases: {
              nodes: [{
                tagName: upstreamTag,
                isDraft: false,
                releaseAssets: { nodes: [{ name: "Example.ipa" }] },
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
        assets: assetMinutesAgo == null
          ? []
          : ["apps.json", "apps-acg.json", "apps-games.json", "apps-other.json"].map((name) => ({
            name, updated_at: ago(assetMinutesAgo),
          })),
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

test("dispatches when an upstream tag moved", async () => {
  const state = kv();
  const calls = serve({ upstreamTag: "1.1.0", runs: [run("completed", "success", 5)] });
  const result = await checkTarget(target, env(state), quiet);

  assert.equal(result.dispatched, true);
  assert.equal(result.reason, "changed");
  assert.equal(dispatches(calls).length, 1);
  assert.equal(JSON.parse(dispatches(calls)[0].body).event_type, "upstream-release");
  assert.deepEqual(JSON.parse(state.store.get("seen:altstore")), { "acme/example": "1.1.0" });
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
