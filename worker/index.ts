export interface Env {
  PLANTNET_API_KEY?: string;
  INAT_CLIENT_ID?: string;
  INAT_OAUTH_TOKEN?: string;
}

const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type,Authorization"
};
const encoder = new TextEncoder();
let cachedInatJwt: { token: string; expiresAt: number } | null = null;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { ...cors, "Content-Type": "application/json", "Cache-Control": "no-store" }
  });

function base64Url(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function htmlEscape(value: unknown): string {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[char] || char);
}

function htmlPage(title: string, message: string, status = 200, token?: string): Response {
  const tokenMarkup = token
    ? `<h2>OAuth access token</h2><p>Copy this value and save it in GitHub as the repository secret <strong>INAT_OAUTH_TOKEN</strong>. Treat it like a password. Do not share it in chat, issues, or source code.</p><textarea readonly rows="5" autofocus>${htmlEscape(token)}</textarea><p>After saving the secret, run the “Deploy optional identification Worker” workflow again.</p>`
    : "";
  const body = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><title>${htmlEscape(title)}</title><style>body{font:16px system-ui,sans-serif;max-width:680px;margin:8vh auto;padding:24px;line-height:1.5;color:#17251d}h1{font-size:1.6rem}textarea{box-sizing:border-box;width:100%;padding:12px;font:13px monospace;overflow-wrap:anywhere}p{overflow-wrap:anywhere}</style></head><body><h1>${htmlEscape(title)}</h1><p>${htmlEscape(message)}</p>${tokenMarkup}</body></html>`;
  return new Response(body, {
    status,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store, max-age=0",
      "Pragma": "no-cache",
      "Referrer-Policy": "no-referrer",
      "X-Content-Type-Options": "nosniff",
      "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    }
  });
}

function readCookie(request: Request, name: string): string | null {
  const cookie = request.headers.get("Cookie") || "";
  for (const part of cookie.split(";")) {
    const separator = part.indexOf("=");
    if (separator < 0) continue;
    if (part.slice(0, separator).trim() === name) {
      return decodeURIComponent(part.slice(separator + 1).trim());
    }
  }
  return null;
}

function clearOauthCookies(headers: Headers): void {
  headers.append("Set-Cookie", "inat_pkce_verifier=; Path=/api/inat/; HttpOnly; Secure; SameSite=Lax; Max-Age=0");
  headers.append("Set-Cookie", "inat_oauth_state=; Path=/api/inat/; HttpOnly; Secure; SameSite=Lax; Max-Age=0");
}

function withClearedOauthCookies(response: Response): Response {
  const headers = new Headers(response.headers);
  clearOauthCookies(headers);
  return new Response(response.body, { status: response.status, statusText: response.statusText, headers });
}

async function beginInatOauth(requestUrl: URL, env: Env): Promise<Response> {
  if (!env.INAT_CLIENT_ID) {
    return htmlPage("iNaturalist is not configured", "The Worker does not yet have INAT_CLIENT_ID. Add it as a GitHub repository secret and deploy the Worker first.", 503);
  }

  const verifier = base64Url(crypto.getRandomValues(new Uint8Array(32)));
  const state = base64Url(crypto.getRandomValues(new Uint8Array(24)));
  const challenge = base64Url(new Uint8Array(await crypto.subtle.digest("SHA-256", encoder.encode(verifier))));
  const redirectUri = `${requestUrl.origin}/api/inat/callback`;
  const authorize = new URL("https://www.inaturalist.org/oauth/authorize");
  authorize.searchParams.set("client_id", env.INAT_CLIENT_ID);
  authorize.searchParams.set("redirect_uri", redirectUri);
  authorize.searchParams.set("response_type", "code");
  authorize.searchParams.set("state", state);
  authorize.searchParams.set("code_challenge_method", "S256");
  authorize.searchParams.set("code_challenge", challenge);

  const headers = new Headers({ Location: authorize.toString(), "Cache-Control": "no-store" });
  headers.append("Set-Cookie", `inat_pkce_verifier=${encodeURIComponent(verifier)}; Path=/api/inat/; HttpOnly; Secure; SameSite=Lax; Max-Age=600`);
  headers.append("Set-Cookie", `inat_oauth_state=${encodeURIComponent(state)}; Path=/api/inat/; HttpOnly; Secure; SameSite=Lax; Max-Age=600`);
  return new Response(null, { status: 302, headers });
}

async function finishInatOauth(request: Request, requestUrl: URL, env: Env): Promise<Response> {
  const params = requestUrl.searchParams;
  if (params.has("error")) {
    return withClearedOauthCookies(htmlPage("iNaturalist authorization was not completed", "iNaturalist returned an authorization error. Close this page and start the connection again.", 400));
  }
  const code = params.get("code");
  const state = params.get("state");
  const savedState = readCookie(request, "inat_oauth_state");
  const verifier = readCookie(request, "inat_pkce_verifier");
  if (!env.INAT_CLIENT_ID || !code || !state || !savedState || !verifier || state !== savedState) {
    return withClearedOauthCookies(htmlPage("Authorization check failed", "The authorization session is missing or expired. Start again from the Worker connection link.", 400));
  }

  try {
    const form = new URLSearchParams({
      client_id: env.INAT_CLIENT_ID,
      code,
      redirect_uri: `${requestUrl.origin}/api/inat/callback`,
      grant_type: "authorization_code",
      code_verifier: verifier
    });
    const response = await fetch("https://www.inaturalist.org/oauth/token", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
      body: form,
      redirect: "manual",
      cache: "no-store"
    });
    if (!response.ok) {
      return withClearedOauthCookies(htmlPage("iNaturalist token exchange failed", `iNaturalist rejected the authorization-code exchange (HTTP ${response.status}). Check the registered redirect URI and try again.`, 502));
    }
    const payload = await response.json() as { access_token?: unknown };
    if (typeof payload.access_token !== "string" || !payload.access_token) {
      return withClearedOauthCookies(htmlPage("iNaturalist token exchange failed", "iNaturalist did not return an OAuth access token. Try the connection again.", 502));
    }
    const page = htmlPage("iNaturalist connected", "Authorization succeeded. This OAuth token is used only by the Worker to request short-lived iNaturalist API JWTs.", 200, payload.access_token);
    return withClearedOauthCookies(page);
  } catch {
    return withClearedOauthCookies(htmlPage("iNaturalist connection failed", "The Worker could not complete the secure token exchange. Try again.", 502));
  }
}

async function getInatJwt(env: Env): Promise<string> {
  if (!env.INAT_OAUTH_TOKEN) throw new Error("iNaturalist OAuth is not configured");
  if (cachedInatJwt && cachedInatJwt.expiresAt > Date.now() + 60_000) return cachedInatJwt.token;

  const response = await fetch("https://www.inaturalist.org/users/api_token", {
    headers: {
      Authorization: `Bearer ${env.INAT_OAUTH_TOKEN}`,
      Accept: "application/json"
    },
    redirect: "manual",
    cache: "no-store"
  });
  if (!response.ok) throw new Error(`iNaturalist JWT renewal failed (HTTP ${response.status})`);
  const payload = await response.json() as { api_token?: unknown };
  if (typeof payload.api_token !== "string" || !payload.api_token) {
    throw new Error("iNaturalist did not return an API JWT");
  }
  // iNaturalist JWTs expire after 24 hours; cache for 23 hours in this Worker isolate.
  cachedInatJwt = { token: payload.api_token, expiresAt: Date.now() + 23 * 60 * 60 * 1000 };
  return cachedInatJwt.token;
}

async function proxyInat(photo: File, env: Env): Promise<Response> {
  if (!env.INAT_OAUTH_TOKEN) return json({ error: "iNaturalist identification is not configured" }, 503);
  const form = new FormData();
  form.append("image", photo, photo.name || "sighting.jpg");

  let jwt = await getInatJwt(env);
  let upstream = await fetch("https://api.inaturalist.org/v1/computervision/score_image", {
    method: "POST",
    headers: { Authorization: jwt },
    body: form
  });
  if (upstream.status === 401) {
    cachedInatJwt = null;
    jwt = await getInatJwt(env);
    upstream = await fetch("https://api.inaturalist.org/v1/computervision/score_image", {
      method: "POST",
      headers: { Authorization: jwt },
      body: form
    });
  }
  return new Response(await upstream.text(), {
    status: upstream.status,
    headers: { ...cors, "Content-Type": upstream.headers.get("content-type") || "application/json", "Cache-Control": "no-store" }
  });
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    if (request.method === "OPTIONS") return new Response(null, { headers: cors });
    const url = new URL(request.url);

    if (url.pathname === "/api/status" && request.method === "GET") {
      return json({ plantnet: Boolean(env.PLANTNET_API_KEY), inat: Boolean(env.INAT_OAUTH_TOKEN) });
    }
    if (url.pathname === "/api/inat/connect" && request.method === "GET") return beginInatOauth(url, env);
    if (url.pathname === "/api/inat/callback" && request.method === "GET") return finishInatOauth(request, url, env);

    if (request.method !== "POST") return json({ error: "Method not allowed" }, 405);
    const provider = url.pathname === "/api/identify/plants" ? "plants" : url.pathname === "/api/identify/inat" ? "inat" : null;
    if (!provider) return json({ error: "Not found" }, 404);
    if (provider === "plants" && !env.PLANTNET_API_KEY) return json({ error: "Pl@ntNet identification is not configured" }, 503);
    if (provider === "inat" && !env.INAT_OAUTH_TOKEN) return json({ error: "iNaturalist identification is not configured" }, 503);

    try {
      const incoming = await request.formData();
      const photo = incoming.get("photo");
      if (!(photo instanceof File)) return json({ error: "A photo field is required" }, 400);

      if (provider === "inat") return await proxyInat(photo, env);

      const form = new FormData();
      form.append("images", photo, photo.name || "sighting.jpg");
      form.append("organs", "auto");
      const endpoint = "https://my-api.plantnet.org/v2/identify/all?api-key=" + encodeURIComponent(env.PLANTNET_API_KEY!);
      const upstream = await fetch(endpoint, { method: "POST", body: form });
      return new Response(await upstream.text(), {
        status: upstream.status,
        headers: { ...cors, "Content-Type": upstream.headers.get("content-type") || "application/json", "Cache-Control": "no-store" }
      });
    } catch (error) {
      const message = error instanceof Error ? error.message : "Provider request failed";
      return json({ error: message }, 502);
    }
  }
};
