// Watches upstream releases and data feeds, then asks the owning repository's workflow to
// run only when something actually moved. One Worker, one cron; each target keeps its own
// signature in KV so a repeated run costs nothing.

const GITHUB = "https://api.github.com";
const CONCURRENCY = 8;

const TARGETS = [
  {
    // Compare every upstream app release against the version the published catalog uses.
    id: "altstore",
    repo: "laincat/AltStore",
    workflow: "update-source.yml",
    kind: "catalog",
    catalog: "https://github.com/laincat/AltStore/releases/latest/download/apps.json",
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
  const response = await fetch(url, { ...init, headers: { ...headers(env), ...init.headers } });
  if (!response.ok) throw new Error(`${response.status} ${url}`);
  return response;
}

async function json(url, env, init = {}) {
  return (await get(url, env, init)).json();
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

async function catalogSignature(target, env) {
  const catalog = await json(target.catalog, env);
  const known = catalogTags(catalog);
  const upstream = await mapLimit([...known.keys()], CONCURRENCY, async (repo) => {
    try {
      const releases = await json(`${GITHUB}/repos/${repo}/releases?per_page=5`, env);
      const release = (releases || [])
        .filter((item) => !item.draft)
        // Rolling channel tags such as "nightly" never become the stable entry this
        // catalog tracks, so only version-like tags count.
        .filter((item) => versionLike(item.tag_name))
        .find(hasIpa);
      return release ? release.tag_name : null;
    } catch (error) {
      return null;
    }
  });
  const pending = Object.entries(upstream)
    .filter(([repo, tag]) => tag && tag !== known.get(repo))
    .map(([repo, tag]) => `${repo} ${known.get(repo)} -> ${tag}`);
  return { state: upstream, pending };
}

function urlsFrom(target, text) {
  const urls = [...new Set((text.match(/https:\/\/[^"'\s\\]+/g) || []).filter((url) => /\.(txt|json|gz|conf|yaml|yml|list|dat|csv)$/i.test(url)))];
  return urls.slice(0, 40);
}

async function probe(url) {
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

async function busy(target, env) {
  const runs = await json(`${GITHUB}/repos/${target.repo}/actions/workflows/${target.workflow}/runs?per_page=3`, env);
  return (runs.workflow_runs || []).some((run) =>
    ["in_progress", "queued", "requested", "waiting"].includes(run.status));
}

async function dispatch(target, env) {
  await get(`${GITHUB}/repos/${target.repo}/actions/workflows/${target.workflow}/dispatches`, env, {
    method: "POST",
    body: JSON.stringify({ ref: "main", event_type: "upstream-release" }),
  });
}

export async function checkTarget(target, env, log = console) {
  const key = `seen:${target.id}`;
  const previous = JSON.parse((await env.STATE.get(key)) || "null");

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

  if (!pending.length) {
    if (!previous) await env.STATE.put(key, JSON.stringify(current));
    return { target: target.id, dispatched: false, pending: [] };
  }
  if (await busy(target, env)) {
    return { target: target.id, dispatched: false, pending, busy: true };
  }
  await dispatch(target, env);
  await env.STATE.put(key, JSON.stringify(current));
  log.log?.(`${target.id}: dispatched for ${pending.slice(0, 5).join(", ")}`);
  return { target: target.id, dispatched: true, pending };
}

export async function check(env, log = console) {
  const results = [];
  for (const target of TARGETS) {
    try {
      results.push(await checkTarget(target, env, log));
    } catch (error) {
      results.push({ target: target.id, error: error.message });
    }
  }
  return results;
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
