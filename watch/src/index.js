// Polls every upstream release and asks the updated workflow to run only when a version
// moves past what the published catalog already points at. Stateless apart from one KV
// key that remembers which upstream tags we already reacted to.

const CATALOG = "https://github.com/laincat/AltStore/releases/latest/download/apps.json";
const WORKFLOW = "update-source.yml";
const REPO = "laincat/AltStore";
const GITHUB = "https://api.github.com";
const CONCURRENCY = 8;

function headers(env) {
  return {
    authorization: `Bearer ${env.GITHUB_TOKEN}`,
    accept: "application/vnd.github+json",
    "user-agent": "altstore-upstream-watch",
  };
}

export function repoOf(version) {
  const source = version?.source || version?.downloadURL || "";
  const match = /^https:\/\/github\.com\/([^/]+)\/([^/]+)\/releases\//.exec(source);
  return match ? `${match[1]}/${match[2]}` : null;
}

// The catalog keeps one stable release per app; any upstream release at or newer than
// that tag is already covered, so only a different tag can mean "there is something new".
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

async function json(url, env, init = {}) {
  const response = await fetch(url, { ...init, headers: { ...headers(env), ...init.headers } });
  if (!response.ok) throw new Error(`${response.status} ${url}`);
  return response.json();
}

async function newestTag(repo, env) {
  const releases = await json(`${GITHUB}/repos/${repo}/releases?per_page=5`, env);
  // Only releases that actually ship an iOS build can move this catalog; a new Android
  // or desktop tag with the same repo would otherwise trigger a pointless run.
  const release = (releases || [])
    .filter((item) => !item.draft)
    // Rolling channel tags such as "nightly" move constantly and never become the stable
    // entry this catalog tracks, so only version-like tags (which carry digits) count.
    .filter((item) => /\d/.test(item.tag_name || ""))
    .find((item) => (item.assets || []).some((asset) => asset.name.toLowerCase().endsWith(".ipa")));
  return release ? release.tag_name : null;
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

function busy(runs) {
  return (runs || []).some((run) => ["in_progress", "queued", "requested", "waiting"].includes(run.status));
}

export async function check(env, log = console) {
  const catalog = await json(CATALOG, env);
  const known = catalogTags(catalog);
  const seen = JSON.parse((await env.STATE.get("seen")) || "{}");

  const upstream = await mapLimit([...known.keys()], CONCURRENCY, async (repo) => {
    try {
      return await newestTag(repo, env);
    } catch (error) {
      log.warn?.(`skip ${repo}: ${error.message}`);
      return null;
    }
  });

  const pending = Object.entries(upstream)
    .filter(([repo, tag]) => tag && tag !== known.get(repo) && seen[repo] !== tag)
    .map(([repo, tag]) => ({ repo, tag, was: known.get(repo) }));

  if (!pending.length) {
    log.log?.(`no upstream release is ahead of the catalog (${known.size} repos)`);
    return { dispatched: false, pending: [] };
  }

  const runs = await json(`${GITHUB}/repos/${REPO}/actions/workflows/${WORKFLOW}/runs?per_page=3`, env);
  if (busy(runs.workflow_runs)) {
    log.log?.("update workflow is already running; leaving this round to it");
    return { dispatched: false, pending, busy: true };
  }

  await json(`${GITHUB}/repos/${REPO}/actions/workflows/${WORKFLOW}/dispatches`, env, {
    method: "POST",
    body: JSON.stringify({ ref: "main", event_type: "upstream-release" }),
  });

  for (const item of pending) seen[item.repo] = item.tag;
  await env.STATE.put("seen", JSON.stringify(seen));
  log.log?.(`dispatched for ${pending.map((item) => `${item.repo} ${item.was}->${item.tag}`).join(", ")}`);
  return { dispatched: true, pending };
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
