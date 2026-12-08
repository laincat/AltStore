// Watches upstream releases and data feeds, then asks the owning repository's workflow to
// run only when something actually moved. One Worker, one cron; each target keeps its own
// signature in KV so a repeated run costs nothing.
//
// A dispatch is not a guarantee. On 2026-12-07 the 19:22 dispatch for AltStore stayed
// "queued" with no jobs for 5.5 hours (GitHub never started it, and the API refused to
// cancel: "has not been queued yet"). The old `busy()` read that as healthy work in
// progress and blocked every retry, so three upstream versions sat unpublished until
// someone dispatched by hand. Two redundancies now cover that:
//   · a queued run that never starts is treated as stuck, not as work in progress;
//   · when nothing moved upstream but the published source itself has not been refreshed
//     for STALE_MINUTES, a "stale nudge" dispatch is sent, with backoff so a broken
//     pipeline is not hammered.

const GITHUB = "https://api.github.com";
let SUBREQUESTS = 0;
const CONCURRENCY = 8;

// Minutes. STALE_MINUTES is how old the published source may get before we prod the
// pipeline; BACKOFF_MINUTES is the spacing of repeated nudges (index = consecutive
// nudges), so a permanently broken pipeline is retried at 1.5h / 2h / 3h / 4h.
const STALE_MINUTES = 90;
const BACKOFF_MINUTES = [90, 120, 180, 240];
// A run may legitimately wait in the concurrency queue, but not for hours.
const STUCK_MINUTES = 20;
const ACTIVE_STATUSES = ["in_progress", "queued", "requested", "waiting", "pending"];

const TARGETS = [
  {
    // Compare every upstream app release against the version the published catalog uses.
    id: "altstore",
    repo: "laincat/AltStore",
    workflow: "update-source.yml",
    kind: "catalog",
    catalog: "https://github.com/laincat/AltStore/releases/latest/download/apps.json",
    // The sources this workflow publishes; their age is the "is the subscription fresh" clock.
    freshness: { path: "apps.json", release: "latest" },
  },
  {
    // Public IP feeds the MMDB build consumes; the token-gated IPInfo file stays on cron.
    id: "geoip",
    repo: "laincat/GeoIP",
    workflow: "build.yml",
    kind: "probe",
    listing: "https://raw.githubusercontent.com/laincat/GeoIP/main/config.json",
  },
  {
    // Remote rule sets the generator merges; the listing already lists every source URL.
    id: "rules",
    repo: "laincat/Rules",
    workflow: "gen-rulesets.yml",
    kind: "probe",
    listing: "https://raw.githubusercontent.com/laincat/Rules/main/source-status.json",
  },
];

function headers(env) {
  return {
    authorization: `Bearer ${env.GITHUB_TOKEN}`,
    accept: "application/vnd.github+json",
    "user-agent": "altstore-upstream-watch",
  };
}

async function get(url, env, init = {}) {
  SUBREQUESTS += 1;
  const response = await fetch(url, { ...init, headers: { ...headers(env), ...init.headers } });
  if (!response.ok) throw new Error(`${response.status} ${url}`);
  return response;
}

async function json(url, env, init = {}) {
  return (await get(url, env, init)).json();
}

async function optional(url, env, init) {
  try {
    return await json(url, env, init);
  } catch {
    return null;
  }
}

async function mapLimit(items, limit, worker) {
  const queue = [...items];
  const results = {};
  await Promise.all(Array.from({ length: Math.min(limit, queue.length) }, async () => {
    while (queue.length) {
      const item = queue.shift();
      results[item] = await worker(item);
    }
  }));
  return results;
}

const versionLike = (tag) => /\d/.test(tag || "");
const hasIpa = (release) => (release.assets || []).some((asset) => asset.name.toLowerCase().endsWith(".ipa"));

function parseTime(value) {
  const parsed = Date.parse(value || "");
  return Number.isFinite(parsed) ? parsed : null;
}

// null/unknown age counts as "infinitely old" so a missing signal never blocks a retry.
function minutesSince(timestamp) {
  return timestamp == null ? Infinity : (Date.now() - timestamp) / 60000;
}

const round = (value) => (Number.isFinite(value) ? Math.round(value) : null);

export function repoOf(version) {
  const source = version?.source || version?.downloadURL || "";
  const match = /^https:\/\/github\.com\/([^/]+)\/([^/]+)\/releases\//.exec(source);
  return match ? `${match[1]}/${match[2]}` : null;
}

function catalogTags(catalog) {
  const tags = new Map();
  for (const app of catalog.apps || []) {
    const version = (app.releaseChannels || [])
      .flatMap((channel) => channel.releases || [])
      .find((release) => release.downloadURL) || app.versions?.[0];
    const repo = repoOf(version);
    if (repo && version?.releaseTag) tags.set(repo, version.releaseTag);
  }
  return tags;
}

// Free Workers allow 50 subrequests per invocation, so releases are read in batches
// through one GraphQL query per chunk instead of one request per repository.
const BATCH = 20;
const GRAPHQL = "https://api.github.com/graphql";

async function batchReleases(repos, env) {
  const fields = repos.map((repo, index) => {
    const [owner, name] = repo.split("/");
    return `r${index}: repository(owner: ${JSON.stringify(owner)}, name: ${JSON.stringify(name)})` +
      ` { releases(first: 3, orderBy: {field: CREATED_AT, direction: DESC})` +
      ` { nodes { tagName isDraft releaseAssets(first: 15) { nodes { name } } } } }`;
  });
  const response = await json(GRAPHQL, env, {
    method: "POST",
    body: JSON.stringify({ query: `query { ${fields.join(" ")} }` }),
  });
  const out = {};
  repos.forEach((repo, index) => {
    const node = response.data?.[`r${index}`];
    const release = (node?.releases?.nodes || [])
      .filter((item) => !item.isDraft && versionLike(item.tagName))
      .find((item) => (item.releaseAssets?.nodes || []).some((asset) => asset.name.toLowerCase().endsWith(".ipa")));
    out[repo] = release ? release.tagName : null;
  });
  return out;
}

async function catalogSignature(target, env) {
  const catalog = await json(target.catalog, env);
  const known = catalogTags(catalog);
  const repos = [...known.keys()];
  const chunks = [];
  for (let index = 0; index < repos.length; index += BATCH) chunks.push(repos.slice(index, index + BATCH));
  const upstream = {};
  for (const chunk of chunks) Object.assign(upstream, await batchReleases(chunk, env));
  const pending = Object.entries(upstream)
    .filter(([repo, tag]) => tag && tag !== known.get(repo))
    .map(([repo, tag]) => `${repo} ${known.get(repo)} -> ${tag}`);
  return { state: upstream, pending };
}

function urlsFrom(target, text) {
  // Extensionless feeds (cloudflare/ips-v4, telegram CIDR) matter as much as the
  // .txt/.json ones, so keep any https URL and only bound the count.
  const urls = [...new Set(text.match(/https:\/\/[^"'\s\\]+/g) || [])];
  return urls.slice(0, 12);
}

async function probe(url) {
  SUBREQUESTS += 1;
  const response = await fetch(url, {
    method: "HEAD",
    headers: { "user-agent": "altstore-upstream-watch", "accept-encoding": "identity" },
    redirect: "follow",
  });
  if (!response.ok) throw new Error(String(response.status));
  const validator = [response.headers.get("etag"), response.headers.get("last-modified"),
    response.headers.get("content-length")].filter(Boolean).join("|");
  return validator || null;
}

async function probeSignature(target, env) {
  const listing = await get(target.listing, env).then((response) => response.text());
  const urls = urlsFrom(target, listing);
  const state = await mapLimit(urls, CONCURRENCY, async (url) => {
    try {
      return await probe(url);
    } catch (error) {
      return null;
    }
  });
  const pending = [];
  return { state, pending, urls };
}

function diffProbe(target, previous, current, urls) {
  if (!previous) return [];
  return urls.filter((url) => current[url] && previous[url] && current[url] !== previous[url]);
}

async function workflowRuns(target, env) {
  const data = await json(
    `${GITHUB}/repos/${target.repo}/actions/workflows/${target.workflow}/runs?per_page=10`, env);
  return data.workflow_runs || [];
}

// Splits "there is a run in flight" from "GitHub accepted a run and never started it".
// Only an actually started run counts as busy; a queued run older than STUCK_MINUTES is
// an outage, and its whole point is that it must not block the next dispatch.
export function runState(runs) {
  const active = runs.filter((run) => ACTIVE_STATUSES.includes(run.status));
  const running = active.filter((run) => run.status === "in_progress");
  const waiting = active.filter((run) => run.status !== "in_progress");
  const newestWaiting = waiting.reduce(
    (best, run) => Math.max(best, parseTime(run.created_at) || 0), 0);
  const stuck = !running.length && waiting.length > 0 && minutesSince(newestWaiting) >= STUCK_MINUTES;
  const finished = runs
    .filter((run) => run.conclusion === "success")
    .map((run) => parseTime(run.updated_at) || parseTime(run.created_at))
    .filter(Boolean);
  return {
    busy: active.length > 0 && !stuck,
    stuck,
    lastSuccess: finished.length ? Math.max(...finished) : null,
  };
}

// How long the published source has gone without moving. Two signals, newest wins:
// the workflow's last successful run (it re-reads upstream every time) and the published
// apps.json itself (last commit on that path, plus the Release attachment upload time).
export async function staleness(target, env, lastSuccess) {
  const stamps = [lastSuccess].filter(Boolean);
  if (target.freshness) {
    const commits = await optional(
      `${GITHUB}/repos/${target.repo}/commits?path=${encodeURIComponent(target.freshness.path)}&per_page=1`, env);
    const modified = parseTime(commits?.[0]?.commit?.committer?.date);
    if (modified) stamps.push(modified);
    const release = await optional(
      `${GITHUB}/repos/${target.repo}/releases/tags/${target.freshness.release}`, env);
    for (const asset of release?.assets || []) {
      const uploaded = parseTime(asset.updated_at);
      if (uploaded) stamps.push(uploaded);
    }
  }
  if (!stamps.length) return null;
  return minutesSince(Math.max(...stamps));
}

async function dispatch(target, env) {
  // Every watched workflow listens on repository_dispatch; the workflow_dispatch
  // endpoint takes inputs instead of an event type and would reject this payload.
  await get(`${GITHUB}/repos/${target.repo}/dispatches`, env, {
    method: "POST",
    body: JSON.stringify({ event_type: "upstream-release" }),
  });
}

async function noteNudge(target, env, streak, log) {
  await env.STATE.put(`nudge:${target.id}`, JSON.stringify({ at: new Date().toISOString(), streak }));
  log.log?.(`${target.id}: stale nudge dispatched (streak ${streak})`);
}

export async function checkTarget(target, env, log = console) {
  const key = `seen:${target.id}`;
  const nudgeKey = `nudge:${target.id}`;
  const previous = JSON.parse((await env.STATE.get(key)) || "null");
  const nudge = JSON.parse((await env.STATE.get(nudgeKey)) || "null");

  let current;
  let pending;
  if (target.kind === "catalog") {
    const result = await catalogSignature(target, env);
    current = result.state;
    pending = result.pending;
  } else {
    const result = await probeSignature(target, env);
    current = result.state;
    pending = diffProbe(target, previous, current, result.urls);
  }

  const health = runState(await workflowRuns(target, env));

  if (pending.length) {
    if (health.busy) {
      return { target: target.id, dispatched: false, pending, busy: true };
    }
    await dispatch(target, env);
    await env.STATE.put(key, JSON.stringify(current));
    // A real change restarts the nudge ladder.
    if (nudge?.streak) {
      await env.STATE.put(nudgeKey, JSON.stringify({ at: nudge.at, streak: 0 }));
    }
    log.log?.(`${target.id}: dispatched for ${pending.slice(0, 5).join(", ")}` +
      (health.stuck ? " (previous run never started)" : ""));
    return { target: target.id, dispatched: true, pending, reason: health.stuck ? "stuck-run" : "changed" };
  }

  if (!previous) {
    await env.STATE.put(key, JSON.stringify(current));
    return { target: target.id, dispatched: false, pending: [] };
  }

  const age = await staleness(target, env, health.lastSuccess);
  const streak = nudge?.streak || 0;
  const interval = BACKOFF_MINUTES[Math.min(streak, BACKOFF_MINUTES.length - 1)];
  const sinceNudge = minutesSince(parseTime(nudge?.at));
  const result = { target: target.id, pending: [], stale: round(age) };
  if (age == null || age < interval) {
    // Nothing moved upstream and the source is still recent: leave everything alone.
    // A finished outage resets the ladder so the next one starts at the base interval.
    if (streak > 0 && age != null && age < BACKOFF_MINUTES[0]) {
      await env.STATE.put(nudgeKey, JSON.stringify({ at: nudge.at, streak: 0 }));
    }
    return { ...result, dispatched: false };
  }
  if (sinceNudge < interval || health.busy) {
    return { ...result, dispatched: false, busy: health.busy || undefined, backoff: interval };
  }
  await dispatch(target, env);
  await noteNudge(target, env, streak + 1, log);
  return { ...result, dispatched: true, reason: "stale", backoff: interval };
}

export async function check(env, log = console) {
  const results = [];
  for (const target of TARGETS) {
    const before = SUBREQUESTS;
    try {
      const result = await checkTarget(target, env, log);
      results.push({ ...result, subrequests: SUBREQUESTS - before });
    } catch (error) {
      results.push({ target: target.id, error: error.message, subrequests: SUBREQUESTS - before });
    }
  }
  return { total: SUBREQUESTS, results };
}

export default {
  async scheduled(_event, env, ctx) {
    ctx.waitUntil(check(env));
  },
  async fetch(_request, env) {
    const result = await check(env);
    return new Response(JSON.stringify(result, null, 1), {
      headers: { "content-type": "application/json; charset=utf-8" },
    });
  },
};
