/*
 * The author portal worker of ppucdmd.org: a Cloudflare Worker between the author portal
 * (/serum/authors/edit/ on the site) and GitHub. One file, no dependencies: paste it into a new Worker in
 * the Cloudflare dashboard (see portal/README.md).
 *
 * It does three things the static site cannot:
 * - signs an author in with GitHub (the "Author portal" GitHub App), to know their GitHub login. The
 *   author grants no access to anything; the GitHub token is thrown away at once;
 * - uploads a colorization file (.cROMc) as a draft release of the site's repo;
 * - puts a submission on the branch portal/<login> (portal/request.json and the uploaded pictures) and
 *   opens a pull request. The "Author portal" workflow (.github/workflows/portal.yml) checks and applies
 *   it (tools/portal_apply.py) and, for a verified author, merges it.
 *
 * It decides nothing about who may change what: that is up to the workflow, which knows the data.
 *
 * Settings (Worker > Settings > Variables and secrets):
 *   REPO                    the site's repo, e.g. PastorL69/ppucdmdorg
 *   ALLOWED_ORIGINS         where the portal may run, e.g. https://ppucdmd.org,http://127.0.0.1:8000
 *   GITHUB_APP_ID           the App's ID
 *   GITHUB_CLIENT_ID        the App's client ID
 *   GITHUB_CLIENT_SECRET    secret: a client secret of the App
 *   GITHUB_APP_PRIVATE_KEY  secret: a private key of the App (the whole .pem file)
 *   SESSION_SECRET          secret: a long random text, to sign the sign-in
 *
 * Routes:
 *   GET  /login?return=<portal url>   to GitHub to sign in; back to the portal with #portal=<session>
 *   GET  /callback                    GitHub comes back here
 *   GET  /api/me                      { login, id }
 *   GET  /api/pending                 the author's latest submission: its pull request and state
 *   POST /api/upload?name=&slug=&version=&game=   body: the file; a draft release with the file
 *   POST /api/submit                  { request, uploads: { name: base64 } }: the pull request
 */

const UA = "ppucdmd-portal";
const SESSION_HOURS = 12;
const MAX_FILE = 100 * 1024 * 1024;     // Cloudflare's limit for a request body (free plan)
const MAX_PICTURE = 3 * 1024 * 1024;    // one picture, after the portal has made it smaller
const MAX_PICTURES = 40;
const MAX_REQUEST = 400 * 1024;         // request.json
const FILE_TYPES = /\.(cromc|crom|crz)$/i;
const MAX_UPLOADS_A_DAY = 10;           // files one author may upload in 24 hours
const SUBMIT_PAUSE = 10 * 1000;         // between two submissions of one author

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const origin = request.headers.get("Origin") || "";
    const cors = corsHeaders(env, origin);
    try {
      if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
      if (url.pathname === "/login" && request.method === "GET") return await login(request, env, url);
      if (url.pathname === "/callback" && request.method === "GET") return await callback(request, env, url);
      if (url.pathname.startsWith("/api/")) {
        if (!cors["Access-Control-Allow-Origin"]) return json({ error: "Not allowed from this site." }, 403);
        const user = await session(request, env);
        if (!user) return json({ error: "Please sign in again." }, 401, cors);
        if (url.pathname === "/api/me" && request.method === "GET") return json({ login: user.l, id: user.i }, 200, cors);
        if (url.pathname === "/api/pending" && request.method === "GET") return json(await pending(env, user), 200, cors);
        if (url.pathname === "/api/upload" && request.method === "POST") return json(await upload(request, env, url, user), 200, cors);
        if (url.pathname === "/api/submit" && request.method === "POST") return json(await submit(request, env, user), 200, cors);
      }
      return json({ error: "Not found." }, 404, cors);
    } catch (e) {
      const status = e instanceof UserError ? 400 : 500;
      if (status === 500) console.log(e && e.stack || String(e));
      return json({ error: e instanceof UserError ? e.message : "Something went wrong on our side. Please try again later." }, status, cors);
    }
  },
};

class UserError extends Error {}

function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store", ...headers },
  });
}

function allowedOrigins(env) {
  return String(env.ALLOWED_ORIGINS || "").split(",").map((s) => s.trim().replace(/\/$/, "")).filter(Boolean);
}

function corsHeaders(env, origin) {
  if (!origin || !allowedOrigins(env).includes(origin)) return {};
  return {
    "Access-Control-Allow-Origin": origin,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Authorization, Content-Type",
    "Access-Control-Max-Age": "600",
    Vary: "Origin",
  };
}

// ---- Signed tokens (the sign-in session, and the state of a sign-in) ----

const enc = new TextEncoder();

function b64url(bytes) {
  let s = "";
  const b = new Uint8Array(bytes);
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000));
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function unb64url(s) {
  s = s.replace(/-/g, "+").replace(/_/g, "/");
  while (s.length % 4) s += "=";
  const bin = atob(s);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

async function hmacKey(env) {
  if (!env.SESSION_SECRET || env.SESSION_SECRET.length < 32) throw new Error("SESSION_SECRET is missing or too short");
  return crypto.subtle.importKey("raw", enc.encode(env.SESSION_SECRET), { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
}

async function sign(env, data) {
  const body = b64url(enc.encode(JSON.stringify(data)));
  const sig = await crypto.subtle.sign("HMAC", await hmacKey(env), enc.encode(body));
  return body + "." + b64url(sig);
}

async function verify(env, token) {
  const parts = String(token || "").split(".");
  if (parts.length !== 2) return null;
  let ok = false;
  try {
    ok = await crypto.subtle.verify("HMAC", await hmacKey(env), unb64url(parts[1]), enc.encode(parts[0]));
  } catch (e) {
    return null;
  }
  if (!ok) return null;
  const data = JSON.parse(new TextDecoder().decode(unb64url(parts[0])));
  if (!data.e || data.e < Date.now() / 1000) return null;
  return data;
}

async function session(request, env) {
  const m = (request.headers.get("Authorization") || "").match(/^Bearer\s+(\S+)$/);
  const data = m ? await verify(env, m[1]) : null;
  return data && data.k === "s" && data.l ? data : null;
}

// ---- Signing in with GitHub ----

function cookie(request, name) {
  const m = (request.headers.get("Cookie") || "").match(new RegExp("(?:^|;\\s*)" + name + "=([^;]+)"));
  return m ? m[1] : "";
}

async function login(request, env, url) {
  const back = url.searchParams.get("return") || "";
  let target;
  try {
    target = new URL(back);
  } catch (e) {
    return new Response("Missing return address.", { status: 400 });
  }
  if (!allowedOrigins(env).includes(target.origin)) return new Response("Not allowed from this site.", { status: 403 });
  target.hash = "";
  const nonce = b64url(crypto.getRandomValues(new Uint8Array(18)));
  const state = await sign(env, { k: "st", r: target.toString(), n: nonce, e: Math.floor(Date.now() / 1000) + 600 });
  const gh = new URL("https://github.com/login/oauth/authorize");
  gh.searchParams.set("client_id", env.GITHUB_CLIENT_ID);
  gh.searchParams.set("redirect_uri", url.origin + "/callback");
  gh.searchParams.set("state", state);
  gh.searchParams.set("allow_signup", "true");
  return new Response(null, {
    status: 302,
    headers: {
      Location: gh.toString(),
      "Set-Cookie": "portal_nonce=" + nonce + "; Path=/callback; Max-Age=600; HttpOnly; Secure; SameSite=Lax",
      "Cache-Control": "no-store",
    },
  });
}

async function callback(request, env, url) {
  const state = await verify(env, url.searchParams.get("state"));
  const code = url.searchParams.get("code");
  if (!state || state.k !== "st" || !code) return page("The sign-in has expired. Please go back to the portal and sign in again.");
  if (!cookie(request, "portal_nonce") || cookie(request, "portal_nonce") !== state.n) {
    return page("The sign-in could not be checked. Please go back to the portal and sign in again.");
  }
  const tok = await fetch("https://github.com/login/oauth/access_token", {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json", "User-Agent": UA },
    body: JSON.stringify({
      client_id: env.GITHUB_CLIENT_ID,
      client_secret: env.GITHUB_CLIENT_SECRET,
      code,
      redirect_uri: url.origin + "/callback",
    }),
  }).then((r) => r.json());
  if (!tok.access_token) return page("GitHub did not sign you in. Please go back to the portal and try again.");
  const user = await fetch("https://api.github.com/user", {
    headers: { Authorization: "Bearer " + tok.access_token, Accept: "application/vnd.github+json", "User-Agent": UA },
  }).then((r) => r.json());
  // The GitHub token is only needed to learn who signed in: revoke it right away.
  await fetch("https://api.github.com/applications/" + env.GITHUB_CLIENT_ID + "/token", {
    method: "DELETE",
    headers: {
      Authorization: "Basic " + btoa(env.GITHUB_CLIENT_ID + ":" + env.GITHUB_CLIENT_SECRET),
      Accept: "application/vnd.github+json",
      "Content-Type": "application/json",
      "User-Agent": UA,
    },
    body: JSON.stringify({ access_token: tok.access_token }),
  }).catch(() => null);
  if (!user || !user.login) return page("GitHub did not tell us who you are. Please try again.");
  const s = await sign(env, { k: "s", l: user.login, i: user.id, e: Math.floor(Date.now() / 1000) + SESSION_HOURS * 3600 });
  return new Response(null, {
    status: 302,
    headers: {
      Location: state.r + "#portal=" + s,
      "Set-Cookie": "portal_nonce=; Path=/callback; Max-Age=0; HttpOnly; Secure; SameSite=Lax",
      "Cache-Control": "no-store",
    },
  });
}

function page(message) {
  const html = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">' +
    "<title>Author portal</title><body style=\"font:16px/1.5 system-ui,sans-serif;background:#05080a;color:#e8f4f6;" +
    'display:grid;place-items:center;min-height:90vh;margin:0"><p style="max-width:32em;padding:24px">' +
    message.replace(/[<>&]/g, "") + "</p></body>";
  return new Response(html, { status: 400, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" } });
}

// ---- The GitHub App: an installation token for the repo ----

function der(tag, bytes) {
  const len = bytes.length;
  let head;
  if (len < 0x80) head = [len];
  else if (len < 0x100) head = [0x81, len];
  else if (len < 0x10000) head = [0x82, len >> 8, len & 0xff];
  else head = [0x83, len >> 16, (len >> 8) & 0xff, len & 0xff];
  const out = new Uint8Array(1 + head.length + len);
  out[0] = tag;
  out.set(head, 1);
  out.set(bytes, 1 + head.length);
  return out;
}

function concat(...parts) {
  const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let i = 0;
  for (const p of parts) { out.set(p, i); i += p.length; }
  return out;
}

async function appKey(env) {
  const pem = String(env.GITHUB_APP_PRIVATE_KEY || "").replace(/\\n/g, "\n");
  const body = pem.replace(/-----[^-]+-----/g, "").replace(/\s+/g, "");
  let key = unb64url(body.replace(/\+/g, "-").replace(/\//g, "_"));
  if (/BEGIN RSA PRIVATE KEY/.test(pem)) {
    // GitHub gives a PKCS#1 key; WebCrypto takes PKCS#8: wrap it.
    const version = new Uint8Array([0x02, 0x01, 0x00]);
    const algorithm = new Uint8Array([0x30, 0x0d, 0x06, 0x09, 0x2a, 0x86, 0x48, 0x86, 0xf7, 0x0d, 0x01, 0x01, 0x01, 0x05, 0x00]);
    key = der(0x30, concat(version, algorithm, der(0x04, key)));
  }
  return crypto.subtle.importKey("pkcs8", key, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["sign"]);
}

let cachedToken = null;

async function installationToken(env) {
  if (cachedToken && cachedToken.until > Date.now() + 120000) return cachedToken.token;
  const now = Math.floor(Date.now() / 1000);
  const head = b64url(enc.encode(JSON.stringify({ alg: "RS256", typ: "JWT" })));
  const claims = b64url(enc.encode(JSON.stringify({ iat: now - 60, exp: now + 540, iss: String(env.GITHUB_APP_ID) })));
  const sig = await crypto.subtle.sign("RSASSA-PKCS1-v1_5", await appKey(env), enc.encode(head + "." + claims));
  const jwt = head + "." + claims + "." + b64url(sig);
  const appHeaders = { Authorization: "Bearer " + jwt, Accept: "application/vnd.github+json", "User-Agent": UA };
  const inst = await fetch("https://api.github.com/repos/" + env.REPO + "/installation", { headers: appHeaders }).then((r) => r.json());
  if (!inst.id) throw new Error("The GitHub App is not installed on " + env.REPO);
  const res = await fetch("https://api.github.com/app/installations/" + inst.id + "/access_tokens", {
    method: "POST",
    headers: appHeaders,
  }).then((r) => r.json());
  if (!res.token) throw new Error("No installation token: " + JSON.stringify(res));
  cachedToken = { token: res.token, until: Date.parse(res.expires_at) };
  return res.token;
}

async function gh(env, path, options = {}) {
  const token = await installationToken(env);
  const res = await fetch(path.startsWith("https://") ? path : "https://api.github.com" + path, {
    ...options,
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/vnd.github+json",
      "User-Agent": UA,
      "X-GitHub-Api-Version": "2022-11-28",
      ...(options.body && !(options.headers || {})["Content-Type"] ? { "Content-Type": "application/json" } : {}),
      ...(options.headers || {}),
    },
  });
  if (options.allow && options.allow.includes(res.status)) return { status: res.status, data: null };
  if (!res.ok) throw new Error("GitHub " + (options.method || "GET") + " " + path + ": " + res.status + " " + (await res.text()).slice(0, 300));
  return { status: res.status, data: res.status === 204 ? null : await res.json() };
}

function branchOf(user) {
  return "portal/" + user.l.toLowerCase();
}

// ---- The author's latest submission ----

async function latestPull(env, user) {
  const owner = env.REPO.split("/")[0];
  const q = "?state=all&sort=created&direction=desc&per_page=1&head=" + encodeURIComponent(owner + ":" + branchOf(user));
  const { data } = await gh(env, "/repos/" + env.REPO + "/pulls" + q);
  return data && data[0] ? data[0] : null;
}

function marker(body, name) {
  const m = String(body || "").match(new RegExp("<!-- portal-" + name + ": ([^>]*?) -->"));
  return m ? m[1].trim() : "";
}

async function pending(env, user) {
  const pr = await latestPull(env, user);
  if (!pr) return { pull: null };
  const labels = (pr.labels || []).map((l) => l.name);
  const state = pr.merged_at ? "merged" : pr.state;
  let status = "checking";
  if (state === "merged") status = "published";
  else if (state === "closed") status = labels.includes("portal: refused") ? "refused" : "closed";
  else if (labels.includes("portal: review")) status = "review";
  else if (labels.includes("portal: publishing")) status = "publishing";
  // The workflow's comment says what it did (or why it could not).
  let message = "";
  if (state !== "open" || status !== "checking") {
    const { data: comments } = await gh(env, "/repos/" + env.REPO + "/issues/" + pr.number + "/comments?per_page=20");
    const mine = (comments || []).filter((c) => c.performed_via_github_app || /\[bot\]$/.test((c.user && c.user.login) || ""));
    if (mine.length) message = mine[mine.length - 1].body;
  }
  // While it is open, the submission itself: the portal shows it, and a new one starts from it.
  let request = null;
  const commit = marker(pr.body, "commit");
  if (state === "open" && /^[0-9a-f]{40}$/.test(commit)) {
    const r = await gh(env, "/repos/" + env.REPO + "/contents/portal/request.json?ref=" + commit, { allow: [404] });
    if (r.data && r.data.content) request = JSON.parse(new TextDecoder().decode(unb64url(r.data.content.replace(/\s/g, "").replace(/\+/g, "-").replace(/\//g, "_"))));
  }
  return {
    pull: { number: pr.number, url: pr.html_url, state, status, created: pr.created_at, updated: pr.updated_at, message },
    request,
  };
}

// ---- Uploading a colorization file: a draft release, published when the submission is merged ----

// The description of a draft release the portal made: also how a submission proves the file is the author's own.
function releaseBody(login) {
  return "Serum colorization file, uploaded through the author portal by @" + login + ".";
}

function clean(s, max) {
  return String(s || "").replace(/[^A-Za-z0-9._-]+/g, "-").replace(/^-+|-+$/g, "").slice(0, max);
}

async function upload(request, env, url, user) {
  const size = Number(request.headers.get("Content-Length") || 0);
  const name = clean(url.searchParams.get("name"), 80);
  const slug = clean(url.searchParams.get("slug"), 60).toLowerCase() || "colorization";
  const version = clean(url.searchParams.get("version"), 30) || "new";
  const game = String(url.searchParams.get("game") || slug).slice(0, 80);
  if (!FILE_TYPES.test(name)) throw new UserError("Upload a Serum file: .cROMc, .cROM or .cRZ.");
  if (!size) throw new UserError("The file is empty.");
  if (size > MAX_FILE) throw new UserError("The file is larger than 100 MB. Please contact us on Discord.");
  // Not more than a few files a day: an upload costs storage, and anyone with a GitHub account can sign in.
  const { data: recent } = await gh(env, "/repos/" + env.REPO + "/releases?per_page=100");
  const since = Date.now() - 24 * 3600 * 1000;
  const today = (recent || []).filter((r) => r.draft && r.body === releaseBody(user.l) && Date.parse(r.created_at) > since);
  if (today.length >= MAX_UPLOADS_A_DAY) throw new UserError("You uploaded " + MAX_UPLOADS_A_DAY + " files today: please try again tomorrow.");
  const stamp = new Date().toISOString().replace(/[-:T]/g, "").slice(0, 12);
  const tag = "serum/" + slug + "/v" + version + "-" + stamp;
  const { data: rel } = await gh(env, "/repos/" + env.REPO + "/releases", {
    method: "POST",
    body: JSON.stringify({
      tag_name: tag,
      name: game + " " + version,
      body: releaseBody(user.l),
      draft: true,
    }),
  });
  // Stream the file on to GitHub, without holding it in memory.
  const { readable, writable } = new FixedLengthStream(size);
  request.body.pipeTo(writable);
  const token = await installationToken(env);
  const up = await fetch("https://uploads.github.com/repos/" + env.REPO + "/releases/" + rel.id + "/assets?name=" + encodeURIComponent(name), {
    method: "POST",
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/vnd.github+json",
      "Content-Type": "application/octet-stream",
      "Content-Length": String(size),
      "User-Agent": UA,
    },
    body: readable,
  });
  if (!up.ok) {
    await gh(env, "/repos/" + env.REPO + "/releases/" + rel.id, { method: "DELETE", allow: [404] });
    throw new Error("Upload to GitHub failed: " + up.status + " " + (await up.text()).slice(0, 200));
  }
  const asset = await up.json();
  return {
    release_id: rel.id,
    tag,
    asset: asset.name,
    size: asset.size,
    url: "https://github.com/" + env.REPO + "/releases/download/" + tag + "/" + encodeURIComponent(asset.name),
  };
}

// ---- A submission: a commit on portal/<login> and a pull request ----

const PICTURE = /^[a-z0-9][a-z0-9-]{0,40}\.(webp|png|jpg)$/;

function isPicture(bytes) {
  const b = bytes;
  const riff = b[0] === 0x52 && b[1] === 0x49 && b[2] === 0x46 && b[3] === 0x46 && b[8] === 0x57 && b[9] === 0x45 && b[10] === 0x42 && b[11] === 0x50;
  const png = b[0] === 0x89 && b[1] === 0x50 && b[2] === 0x4e && b[3] === 0x47;
  const jpg = b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff;
  return riff || png || jpg;
}

function uploadsOf(req) {
  // The pictures a request refers to: names in portal/uploads/.
  const names = new Set();
  const add = (n) => { if (typeof n === "string" && n) names.add(n); };
  const p = req.profile || {};
  if (p.avatar && p.avatar.upload) add(p.avatar.upload);
  for (const c of req.colorizations || []) {
    add(c.backglass_upload);
    for (const n of (c.shots && c.shots.add) || []) add(n);
  }
  return names;
}

async function submit(request, env, user) {
  const text = await request.text();
  if (text.length > MAX_REQUEST + MAX_PICTURES * MAX_PICTURE * 1.4) throw new UserError("The submission is too large.");
  let body;
  try {
    body = JSON.parse(text);
  } catch (e) {
    throw new UserError("The submission is not readable.");
  }
  const req = body.request;
  if (!req || typeof req !== "object") throw new UserError("The submission is not readable.");
  // Who sent it is what the sign-in says, never what the page says.
  req.version = 1;
  req.login = user.l;
  req.github_id = user.i;
  req.submitted = new Date().toISOString();
  if (JSON.stringify(req).length > MAX_REQUEST) throw new UserError("The submission is too large: shorten the texts.");

  const needed = uploadsOf(req);
  const given = body.uploads || {};
  if (Object.keys(given).length > MAX_PICTURES) throw new UserError("Too many pictures at once (at most " + MAX_PICTURES + ").");
  for (const n of needed) if (!PICTURE.test(n)) throw new UserError("A picture has a name that is not allowed.");

  const repo = "/repos/" + env.REPO;
  const branch = branchOf(user);
  const prev = await latestPull(env, user);
  const open = prev && prev.state === "open" ? prev : null;
  if (open && Date.now() - Date.parse(open.updated_at) < SUBMIT_PAUSE) throw new UserError("Please wait a few seconds before sending again.");

  // An uploaded file must be a draft release the portal made for this author: never trust the page's word for
  // it (when the pull request is closed, the workflow publishes or deletes the releases it lists).
  const cols = Array.isArray(req.colorizations) ? req.colorizations : [];
  for (const c of cols) {
    if (!c || typeof c !== "object" || c.file_upload == null) continue;
    const id = Number(c.file_upload && c.file_upload.release_id);
    const r = Number.isInteger(id) && id > 0 ? await gh(env, repo + "/releases/" + id, { allow: [404] }) : { data: null };
    const rel = r.data;
    const asset = rel && rel.assets && rel.assets[0];
    if (!rel || !rel.draft || !String(rel.tag_name).startsWith("serum/") || rel.body !== releaseBody(user.l) || !asset) {
      throw new UserError("An uploaded file is not known (any more). Please upload it again.");
    }
    c.file_upload = {
      release_id: id,
      tag: rel.tag_name,
      asset: asset.name,
      size: asset.size,
      url: "https://github.com/" + env.REPO + "/releases/download/" + rel.tag_name + "/" + encodeURIComponent(asset.name),
    };
  }

  // Pictures of the previous submission that this one still uses are taken over from its commit.
  const carried = {};
  const prevCommit = open ? marker(open.body, "commit") : "";
  const missing = [...needed].filter((n) => !(n in given));
  if (missing.length) {
    if (!/^[0-9a-f]{40}$/.test(prevCommit)) throw new UserError("A picture is missing from the submission. Please add it again.");
    const { data: tree } = await gh(env, repo + "/git/trees/" + prevCommit + "?recursive=1");
    for (const n of missing) {
      const item = (tree.tree || []).find((t) => t.path === "portal/uploads/" + n);
      if (!item) throw new UserError("A picture is missing from the submission. Please add it again.");
      carried[n] = item.sha;
    }
  }

  const reqText = JSON.stringify(req, null, 2);
  const { data: ref } = await gh(env, repo + "/git/ref/heads/main");
  const { data: base } = await gh(env, repo + "/git/commits/" + ref.object.sha);
  const entries = [];
  const blob = async (content, encoding) =>
    (await gh(env, repo + "/git/blobs", { method: "POST", body: JSON.stringify({ content, encoding }) })).data.sha;
  entries.push({ path: "portal/request.json", mode: "100644", type: "blob", sha: await blob(reqText + "\n", "utf-8") });
  for (const n of needed) {
    if (carried[n]) {
      entries.push({ path: "portal/uploads/" + n, mode: "100644", type: "blob", sha: carried[n] });
      continue;
    }
    const b64 = String(given[n] || "").replace(/^data:[^,]*,/, "");
    let bytes;
    try {
      bytes = unb64url(b64.replace(/\+/g, "-").replace(/\//g, "_"));
    } catch (e) {
      throw new UserError("A picture could not be read.");
    }
    if (bytes.length > MAX_PICTURE || bytes.length < 16 || !isPicture(bytes)) throw new UserError("A picture is not a PNG, JPEG or WebP, or larger than 3 MB.");
    entries.push({ path: "portal/uploads/" + n, mode: "100644", type: "blob", sha: await blob(b64, "base64") });
  }
  const { data: tree } = await gh(env, repo + "/git/trees", { method: "POST", body: JSON.stringify({ base_tree: base.tree.sha, tree: entries }) });
  const who = (req.profile && req.profile.name) || req.author || user.l;
  const { data: commit } = await gh(env, repo + "/git/commits", {
    method: "POST",
    body: JSON.stringify({ message: "Author portal: submission by @" + user.l, tree: tree.sha, parents: [ref.object.sha] }),
  });
  const moved = await gh(env, repo + "/git/refs/heads/" + branch, {
    method: "PATCH",
    body: JSON.stringify({ sha: commit.sha, force: true }),
    allow: [404, 422],
  });
  if (moved.status === 404 || moved.status === 422) {
    await gh(env, repo + "/git/refs", { method: "POST", body: JSON.stringify({ ref: "refs/heads/" + branch, sha: commit.sha }) });
  }

  // Draft releases of uploaded files: those of an earlier submission still waiting stay listed.
  const releases = new Set((open ? marker(open.body, "releases") : "").split(",").map((s) => s.trim()).filter((s) => /^\d+$/.test(s)));
  for (const c of cols) if (c && c.file_upload && Number.isInteger(c.file_upload.release_id)) releases.add(String(c.file_upload.release_id));

  // Texts from the page: plain text in the pull request, and no @mentions that would notify people.
  const plain = (s, max) => String(s).replace(/[\r\n<>]/g, " ").replace(/@/g, "@\u200b").slice(0, max);
  const lines = (Array.isArray(body.summary) ? body.summary : []).slice(0, 40).map((s) => "- " + plain(s, 200));
  const prBody = [
    "A submission through the author portal by @" + user.l + (req.kind === "edit" ? "" : " (" + (req.kind === "claim" ? "claims a profile" : "new author") + ")") + ".",
    "",
    lines.length ? "What the portal says changes:\n" + lines.join("\n") : "",
    "",
    "The check below applies it to the data and says whether it goes live at once or waits for a review.",
    "",
    "<!-- portal-login: " + user.l + " -->",
    "<!-- portal-commit: " + commit.sha + " -->",
    "<!-- portal-releases: " + [...releases].join(",") + " -->",
  ].join("\n");
  const title = "Author portal: " + plain(who, 60) + " (@" + user.l + ")";
  let pr;
  if (open) {
    pr = (await gh(env, repo + "/pulls/" + open.number, { method: "PATCH", body: JSON.stringify({ title, body: prBody }) })).data;
  } else {
    pr = (await gh(env, repo + "/pulls", { method: "POST", body: JSON.stringify({ title, body: prBody, head: branch, base: "main" }) })).data;
  }
  return { number: pr.number, url: pr.html_url };
}
