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
const CONCURRENCY = 8;

// Minutes. STALE_MINUTES is how old the published source may get before we prod the
// pipeline; BACKOFF_MINUTES is the spacing of repeated nudges (index = consecutive
// nudges), so a permanently broken pipeline is retried at 1.5h / 2h / 3h / 4h.
const STALE_MINUTES = 90;
const BACKOFF_MINUTES = [STALE_MINUTES, 120, 180, 240];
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
    // The fixed tag reaches the same asset without the extra latest-alias redirect.
    catalog: "https://github.com/laincat/AltStore/releases/download/latest/apps.json",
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
  if (env.requests) env.requests.count += 1;
  const api = new URL(url).origin === GITHUB;
  const response = await fetch(url, {
    ...init, redirect: api ? "manual" : "follow",
    headers: api ? { ...headers(env), ...init.headers } : { "user-agent": "altstore-upstream-watch" },
  });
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
  const match = /^https:\/\/github\.com\/([^/]+)\/([^/]+)\/releases\//i.exec(source);
  return match ? `${match[1]}/${match[2]}` : null;
}

function publishedVersions(app) {
  return app.versions?.length ? app.versions : (app.releaseChannels || []).flatMap(c => c.releases || []);
}

// Keep requests batched for Workers' free-tier subrequest budget. Look up the
// rolling tags directly as they can outlive the recent-release window.
const BATCH = 12;
// Reserve the measured worst-case GeoIP/Rules, freshness-fallback and redirect
// costs. A larger catalog is split into balanced, deterministic 5-minute shards;
// the normal full-catalog Actions updater is still independent of this watcher.
const MAX_CATALOG_BATCHES = 10;
export function catalogShard(repos, now = Date.now()) {
  const ordered = [...repos].sort((a, b) => a.localeCompare(b, "en"));
  const count = Math.max(1, Math.ceil(ordered.length / (BATCH * MAX_CATALOG_BATCHES)));
  const index = Math.floor(now / 300000) % count;
  const start = Math.floor(index * ordered.length / count);
  const end = Math.floor((index + 1) * ordered.length / count);
  return ordered.slice(start, end);
}
const GRAPHQL = "https://api.github.com/graphql";
const RELEASE_FIELDS = `tagName isDraft publishedAt releaseAssets(first: 50) {
  nodes { id name size digest createdAt downloadUrl }
}`;
const ALTSTORE_FEED = "https://apps.altstore.io/";
// The publisher's public feed redirects permanently here. Keep existing KV keys.
const ALTSTORE_FEED_CDN = "https://cdn.altstore.io/file/altstore/apps.json";
const DELTA_FEED_KEY = `${ALTSTORE_FEED}#delta`;
const OFFICIAL_APPS = new Map([
  ["com.rileytestut.AltStore", {
    origin: ALTSTORE_FEED,
    asset: /^https:\/\/cdn\.altstore\.io\/file\/altstore\/apps\/altstore\/\d+(?:_\d+){1,2}\.ipa$/,
  }],
  ["com.rileytestut.Delta", {
    origin: DELTA_FEED_KEY,
    asset: /^https:\/\/cdn\.altstore\.io\/file\/altstore\/apps\/delta\/\d+(?:_\d+){1,2}\.ipa$/,
  }],
]);
const ONE_FEED = "https://yu9191.pages.dev/altsource.json";
const AVPLAY = "https://javrocket.top";

function ipaAsset(repo, asset) {
  const project = repo.toLowerCase();
  if (project === "mrdrvt99/youproextra") return /^YouProExtra_[0-9A-Za-z._+-]+\.ipa$/.test(asset.name);
  if (project === "livecontainer/livecontainer") return asset.name === "LiveContainer+SideStore.ipa";
  if (project === "mengangs/ipadn") return /^iPadn-[0-9A-Za-z._+-]+-lite-unsigned\.ipa$/.test(asset.name);
  if (project === "gunnerkidbt/twitchadblock") return /^tv\.twitch-.*-TwitchAdBlock-.*-no-?plugins\.ipa$/.test(asset.name);
  return /\.ipa$/i.test(asset.name) && !/(?:^|[-_.+])(?:tvos|appletv|simulator|macos)(?:[-_.+]|$)/i.test(asset.name);
}

async function batchReleases(repos, heads, env, freshnessTarget) {
  const fields = repos.map((repo, index) => {
    const [owner, name] = repo.split("/");
    const tag = repo.toLowerCase() === "xanerix/guoapp" ? "app-pre-release" : "nightly";
    const publishedTags = [...(heads.get(repo) || [])].filter(publishedTag => publishedTag !== tag);
    const head = publishedTags.map((publishedTag, index) =>
      `head${index}: release(tagName: ${JSON.stringify(publishedTag)}) { ${RELEASE_FIELDS} }`).join(" ");
    return `r${index}: repository(owner: ${JSON.stringify(owner)}, name: ${JSON.stringify(name)})` +
      ` { releases(first: 12, orderBy: {field: CREATED_AT, direction: DESC}) { nodes { ${RELEASE_FIELDS} } }
          rolling: release(tagName: ${JSON.stringify(tag)}) { ${RELEASE_FIELDS} } ${head} }`;
  });
  if (freshnessTarget) {
    const [owner, name] = freshnessTarget.repo.split("/").map(value => JSON.stringify(value));
    const { path, release } = freshnessTarget.freshness;
    fields.push(`catalogFreshness: repository(owner: ${owner}, name: ${name}) {
      defaultBranchRef { target { ... on Commit { history(first: 1, path: ${JSON.stringify(path)}) {
        nodes { committedDate }
      } } } }
      release(tagName: ${JSON.stringify(release)}) {
        releaseAssets(first: 50) { nodes { updatedAt } pageInfo { hasNextPage } }
      }
    }`);
  }
  const response = await json(GRAPHQL, env, {
    method: "POST",
    body: JSON.stringify({ query: `query { ${fields.join(" ")} }` }),
  });
  if (!response.data) throw new Error("GitHub did not return release data");
  const errors = response.errors || [];
  if (errors.some(error => !error.path?.length)) throw new Error("GitHub returned a batch release error");
  const out = {};
  repos.forEach((repo, index) => {
    const alias = `r${index}`;
    const node = response.data[alias];
    if (!node || errors.some(error => error.path[0] === alias &&
        (error.path.length === 1 || error.path[1] === "releases"))) return;
    const headReleases = Object.entries(node).filter(([key]) => /^head\d+$/.test(key)).map(([, release]) => release);
    const releases = [...(node.releases?.nodes || []), node.rolling, ...headReleases].filter(r => r && !r.isDraft);
    out[repo] = releases.flatMap(release => (release.releaseAssets?.nodes || [])
      .filter(asset => ipaAsset(repo, asset)).map(asset => ({
        key: asset.digest || `${asset.id || `${release.tagName}/${asset.name}`}|${asset.size || ""}`,
        url: asset.downloadUrl, tag: release.tagName, time: asset.createdAt || release.publishedAt,
      })));
  });
  const catalog = response.data.catalogFreshness;
  const attachment = catalog?.release?.releaseAssets;
  const freshness = catalog && Object.hasOwn(catalog, "defaultBranchRef") &&
    (catalog.release === null || attachment?.pageInfo?.hasNextPage === false) &&
    !errors.some(error => error.path[0] === "catalogFreshness")
    ? [catalog.defaultBranchRef?.target?.history?.nodes?.[0]?.committedDate,
       ...(attachment?.nodes || []).map(asset => asset.updatedAt)].map(parseTime).filter(Boolean)
    : null;
  return { releases: out, freshness };
}

const normalizedUrl = (url) => {
  try { return decodeURI(url || ""); } catch { return url; }
};

function deltaAssetVersion(url) {
  return /\/(\d+(?:_\d+){1,2})\.ipa$/.exec(url)?.[1].replaceAll("_", ".");
}

function olderVersion(candidate, current) {
  if (!candidate || !current || !/^\d+(?:\.\d+){1,2}$/.test(current)) return false;
  const candidateParts = candidate.split(".").map(Number);
  const currentParts = current.split(".").map(Number);
  for (let i = 0; i < 3; i += 1) {
    const difference = (candidateParts[i] ?? 0) - (currentParts[i] ?? 0);
    if (difference) return difference < 0;
  }
  return false;
}

async function externalCandidates(catalog, env) {
  const out = {};
  if (catalog.has(ONE_FEED)) {
    const feed = await optional(ONE_FEED, env);
    const app = feed?.apps?.find(a => a.bundleIdentifier === "com.ios151.one");
    if (app) out[ONE_FEED] = (app.versions || [])
      .filter(v => /^https:\/\/yu9191\.pages\.dev\/releases\/\d+\.\d+\.\d+-\d+\/One-unsigned\.ipa$/.test(v.downloadURL))
      .map(v => ({ key: v.sha256 ? `sha256:${v.sha256}` : v.downloadURL, url: v.downloadURL, time: v.date }));
  }
  const official = [...OFFICIAL_APPS].filter(([, app]) => catalog.has(app.origin));
  if (official.length) {
    const feed = await optional(ALTSTORE_FEED_CDN, env);
    for (const [bundleIdentifier, { origin, asset }] of official) {
      const app = feed?.apps?.find(entry => entry.bundleIdentifier === bundleIdentifier);
      if (!app) continue;
      const [current] = catalog.get(origin);
      const deltaVersion = origin === DELTA_FEED_KEY && (current.version || deltaAssetVersion(current.downloadURL));
      out[origin] = (app.versions || [])
        .filter(version => asset.test(version.downloadURL) &&
          (!deltaVersion || !olderVersion(deltaAssetVersion(version.downloadURL), deltaVersion)))
        .map(version => ({ key: version.sha256 ? `sha256:${version.sha256}` : version.downloadURL,
          url: version.downloadURL, time: version.date }));
    }
  }
  if (catalog.has(AVPLAY)) {
    try {
      const page = await get(AVPLAY, env).then(r => r.text());
      const version = /当前版本\s*[:：]\s*(\d+(?:\.\d+)+)/.exec(page)?.[1];
      if (version) {
        const urls = [...page.matchAll(/href=["'](https:\/\/dl\.javrocket\.top\/v([0-9.]+)\/(?:(\d{1,20})\/)?AvPlay-([0-9.]+)\.ipa)["']/gi)]
          .filter(match => match[2] === version && match[4] === version)
          .sort((a, b) => (BigInt(a[3] || 0) < BigInt(b[3] || 0) ? 1 : -1));
        if (urls.length) {
          const url = urls[0][1];
          const validator = await probe(url, env);
          out[AVPLAY] = [{ key: validator ? `${url}|${validator}` : url, url }];
        }
      }
    } catch { /* keep last observations during transient failures */ }
  }
  return out;
}

async function catalogSignature(target, env, previous) {
  const catalog = await json(target.catalog, env);
  const known = new Map();
  const heads = new Map();
  for (const app of catalog.apps || []) {
    const versions = publishedVersions(app);
    for (const version of versions) {
      const repo = repoOf(version);
      const origin = OFFICIAL_APPS.get(app.bundleIdentifier)?.origin || repo ||
        ([ONE_FEED, AVPLAY].includes(version.source) ? version.source : null);
      if (origin === repo && version === versions[0] && version.releaseTag) {
        if (!heads.has(repo)) heads.set(repo, new Set());
        heads.get(repo).add(version.releaseTag);
      }
      if (!origin) continue;
      if (!known.has(origin)) known.set(origin, []);
      known.get(origin).push(version);
    }
  }
  const repos = catalogShard([...known.keys()].filter(key => !key.startsWith("https://")));
  const upstream = await externalCandidates(known, env);
  let freshness = null;
  for (let index = 0; index < repos.length; index += BATCH) {
    const result = await batchReleases(repos.slice(index, index + BATCH), heads, env,
      index === 0 && previous && target.freshness ? target : null);
    Object.assign(upstream, result.releases);
    if (index === 0) freshness = result.freshness;
  }
  const state = Object.fromEntries([...known.keys()].map(origin => [origin, previous?.[origin]]));
  const pending = [];
  for (const [origin, assets] of Object.entries(upstream)) {
    if (!assets.length) continue;
    const incumbent = known.get(origin);
    const urls = new Set(incumbent.map(v => normalizedUrl(v.downloadURL)));
    const digests = new Map(incumbent.filter(v => v.assetDigest).map(v => [v.assetDigest, normalizedUrl(v.downloadURL)]));
    const tags = new Set(incumbent.map(v => v.releaseTag));
    const latestByTag = new Map();
    for (const version of incumbent) {
      const time = parseTime(version.assetUploadedAt || version.publishedAt || version.date) || 0;
      latestByTag.set(version.releaseTag, Math.max(time, latestByTag.get(version.releaseTag) || 0));
    }
    const latestTime = Math.max(0, ...latestByTag.values());
    const seen = Array.isArray(previous?.[origin]) ? previous[origin] : [];
    const candidates = new Map();
    for (const asset of assets) {
      if (!candidates.has(asset.key) || urls.has(normalizedUrl(asset.url))) candidates.set(asset.key, asset);
    }
    const moves = [];
    for (const asset of candidates.values()) {
      const currentUrl = normalizedUrl(asset.url);
      const oldUrl = digests.get(asset.key);
      if (oldUrl) {
        if (currentUrl && currentUrl !== oldUrl && !assets.some(a => normalizedUrl(a.url) === oldUrl)) {
          const move = `move:${asset.key}:${currentUrl}`;
          moves.push(move);
          if (!seen.includes(move)) pending.push(`${origin} official asset moved`);
        }
        continue;
      }
      if (seen.includes(asset.key)) continue;
      const sameUrl = urls.has(normalizedUrl(asset.url));
      const stamp = parseTime(asset.time);
      if (origin === DELTA_FEED_KEY && !sameUrl && (!stamp || stamp <= latestTime)) continue;
      const incumbentTime = latestByTag.get(asset.tag) ?? latestTime;
      if (sameUrl && !seen.length && (!stamp || stamp <= incumbentTime)) continue;
      if (!seen.length && !sameUrl && stamp && stamp <= incumbentTime) continue;
      if (!asset.url && tags.has(asset.tag) && !seen.length) continue;
      pending.push(`${origin} ${asset.tag || "asset"}`);
    }
    // Keep a bounded union so a temporarily absent asset cannot trigger again on reappearance.
    state[origin] = [...new Set([...moves, ...candidates.keys(), ...seen])].slice(0, 768);
  }
  return { state, pending: [...new Set(pending)], freshness };
}

function urlsFrom(text) {
  // Extensionless feeds (cloudflare/ips-v4, telegram CIDR) matter as much as the
  // .txt/.json ones, so keep any https URL and only bound the count.
  const urls = [...new Set(text.match(/https:\/\/[^"'\s\\]+/g) || [])];
  return urls.slice(0, 12);
}

async function probe(url, env, rules = false) {
  if (env.requests) env.requests.count += 1;
  const response = await fetch(url, {
    method: "HEAD",
    headers: { "user-agent": "altstore-upstream-watch", "accept-encoding": "identity" },
    redirect: "follow",
  });
  if (!response.ok) throw new Error(String(response.status));
  const encoding = response.headers.get("content-encoding")?.trim().toLowerCase();
  const length = !rules || !encoding || encoding === "identity" ? response.headers.get("content-length") : null;
  const validator = [response.headers.get("etag"), response.headers.get("last-modified"), length].filter(Boolean).join("|");
  return validator || null;
}

async function probeSignature(target, env) {
  const listing = await get(target.listing, env).then((response) => response.text());
  const urls = urlsFrom(listing);
  const state = await mapLimit(urls, CONCURRENCY, async (url) => {
    try {
      return await probe(url, env, target.id === "rules");
    } catch (error) {
      return null;
    }
  });
  const pending = [];
  return { state, pending, urls };
}

function diffProbe(previous, current, urls) {
  if (!previous) return [];
  return urls.filter((url) => current[url] && previous[url] && current[url] !== previous[url]);
}

// Read existing pipe-delimited KV values without rewriting them. A quoted ETag
// may itself contain a pipe. The weak prefix does not change the opaque value.
function ruleValidator(value, observed = false) {
  const raw = typeof value === "string" ? value : "";
  const match = /^(?:W\/)?("[\x21\x23-\x7e\x80-\xff]*")(?=\||$)/.exec(raw);
  const rest = raw.slice(match?.[0].length || 0);
  const fields = rest.split("|");
  const modified = fields.find(field => /^[a-z]{3}, \d{2} [a-z]{3} \d{4} \d{2}:\d{2}:\d{2} GMT$/i.test(field)
    && parseTime(field) != null);
  // A length stored alongside a legacy ETag may describe compressed bytes.
  // Mark lengths learned from a HEAD without an ETag as safe for future fallback.
  const length = match && !observed ? /(?:^|\|)identity-length=(\d+)(?:\||$)/.exec(rest)?.[1] :
    fields.find(field => /^\d+$/.test(field));
  return { tag: match?.[1], modified, length };
}

function compareRules(previous, current, urls) {
  const pending = [];
  let seeded = false;
  for (const url of urls) {
    const before = ruleValidator(previous[url]);
    const after = ruleValidator(current[url], true);
    if (before.tag && after.tag) {
      if (before.tag !== after.tag) pending.push(url);
      else current[url] = previous[url];
      continue;
    }
    const changed = (before.modified && after.modified && parseTime(before.modified) !== parseTime(after.modified)) ||
      (before.length && after.length && before.length !== after.length);
    const learned = (!before.tag && after.tag) || (!before.modified && after.modified) || (!before.length && after.length);
    if (!changed && !learned) {
      current[url] = previous[url];
      continue;
    }
    if (changed) pending.push(url);
    else seeded = true;

    // Keep the last ETag while advancing fallback signals from a successful HEAD.
    // If an ETag just returned, leave its representation length out of that baseline.
    const tag = after.tag || before.tag;
    const length = after.tag ? undefined : after.length || before.length;
    current[url] = [tag, after.modified || before.modified,
      tag && length ? `identity-length=${length}` : length].filter(Boolean).join("|");
  }
  return { pending, seeded };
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
export async function staleness(target, env, lastSuccess, freshness = null) {
  const stamps = [lastSuccess, ...(freshness || [])].filter(Boolean);
  if (target.freshness && freshness === null) {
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
  const sentKey = `sent:${target.id}`;
  const previous = JSON.parse((await env.STATE.get(key)) || "null");
  const nudge = JSON.parse((await env.STATE.get(nudgeKey)) || "null");

  let current;
  let pending;
  let freshness = null;
  let seeded = false;
  if (target.kind === "catalog") {
    const result = await catalogSignature(target, env, previous);
    current = result.state;
    pending = result.pending;
    freshness = result.freshness;
  } else {
    const result = await probeSignature(target, env);
    current = result.state;
    if (target.id === "rules" && previous) {
      ({ pending, seeded } = compareRules(previous, current, result.urls));
    } else {
      pending = diffProbe(previous, current, result.urls);
    }
  }

  const runs = await workflowRuns(target, env);
  const health = runState(runs);
  const sent = target.kind === "catalog" ? JSON.parse((await env.STATE.get(sentKey)) || "null") : null;
  const sentAt = parseTime(sent?.at);
  if (sentAt && (health.lastSuccess || 0) < sentAt && !health.busy && sent.attempts < 2 && !pending.length) {
    const failed = runs.some(run => ["failure", "cancelled", "timed_out", "startup_failure"].includes(run.conclusion)
      && (parseTime(run.updated_at) || 0) >= sentAt);
    if (failed || health.stuck || minutesSince(sentAt) >= STUCK_MINUTES) {
      await dispatch(target, env);
      await env.STATE.put(sentKey, JSON.stringify({ at: new Date().toISOString(), attempts: sent.attempts + 1 }));
      return { target: target.id, dispatched: true, pending, reason: "retry-unconfirmed-change" };
    }
  }

  if (pending.length) {
    if (health.busy) {
      return { target: target.id, dispatched: false, pending, busy: true };
    }
    await dispatch(target, env);
    await env.STATE.put(key, JSON.stringify(current));
    if (target.kind === "catalog") {
      await env.STATE.put(sentKey, JSON.stringify({ at: new Date().toISOString(), attempts: 1 }));
    }
    // A real change restarts the nudge ladder.
    if (nudge?.streak) {
      await env.STATE.put(nudgeKey, JSON.stringify({ at: nudge.at, streak: 0 }));
    }
    log.log?.(`${target.id}: dispatched for ${pending.slice(0, 5).join(", ")}` +
      (health.stuck ? " (previous run never started)" : ""));
    return { target: target.id, dispatched: true, pending, reason: health.stuck ? "stuck-run" : "changed" };
  }

  if (seeded || (target.kind === "catalog" && previous && JSON.stringify(previous) !== JSON.stringify(current))) {
    await env.STATE.put(key, JSON.stringify(current));
  }

  if (!previous) {
    await env.STATE.put(key, JSON.stringify(current));
    return { target: target.id, dispatched: false, pending: [] };
  }

  const age = await staleness(target, env, health.lastSuccess, freshness);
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
    const requests = { count: 0 };
    const context = { STATE: env.STATE, GITHUB_TOKEN: env.GITHUB_TOKEN, requests };
    try {
      const result = await checkTarget(target, context, log);
      results.push({ ...result, subrequests: requests.count });
    } catch (error) {
      results.push({ target: target.id, error: error.message, subrequests: requests.count });
    }
  }
  return { total: results.reduce((total, result) => total + result.subrequests, 0), results };
}

export default {
  async scheduled(_event, env, ctx) {
    ctx.waitUntil(check(env).then(result => console.log(JSON.stringify(result))));
  },
  async fetch(_request, env) {
    const result = await check(env);
    return new Response(JSON.stringify(result, null, 1), {
      headers: { "content-type": "application/json; charset=utf-8" },
    });
  },
};
