// Ralf & Co. — Bot anti-baneo "Comment LINK -> DM" 24/7 en Cloudflare Workers (plan gratis).
// Rutas:
//   GET  /webhook            verificación de Meta (hub.challenge)
//   POST /webhook            comentarios y DMs de las 9 Páginas FB + 9 cuentas IG
//   GET  /setup?key=ADMIN    suscribe las 9 Páginas a la app (feed + messages) y revisa permisos
//   GET  /health             estado y productos cargados (sin secretos)
// Secrets (npx wrangler secret put ...): META_GRAPH_ACCESS_TOKEN, META_APP_SECRET, META_VERIFY_TOKEN, ADMIN_KEY,
//   opcional GEMINI_API_KEY. KV: BOT_KV.
import { CATALOG } from './catalog.js';
import { decide, parseEvents } from './logic.js';

const GRAPH = 'https://graph.facebook.com/v21.0';
const pageTokenCache = new Map();

const json = (obj, status = 200) => new Response(JSON.stringify(obj, null, 2), {
  status, headers: { 'content-type': 'application/json; charset=utf-8' },
});

async function verifySignature(rawBody, header, secret) {
  if (!header || !header.startsWith('sha256=')) return false;
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const mac = new Uint8Array(await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(rawBody)));
  const hex = [...mac].map((b) => b.toString(16).padStart(2, '0')).join('');
  const given = header.slice(7);
  if (given.length !== hex.length) return false;
  let diff = 0;
  for (let i = 0; i < hex.length; i++) diff |= hex.charCodeAt(i) ^ given.charCodeAt(i);
  return diff === 0;
}

async function graph(method, path, token, body) {
  const res = await fetch(`${GRAPH}/${path}`, {
    method,
    headers: { Authorization: `Bearer ${token}`, ...(body ? { 'content-type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(`${path.split('?')[0]}: ${data?.error?.message || res.status}`);
  return data;
}

async function pageToken(env, pageId) {
  if (pageTokenCache.has(pageId)) return pageTokenCache.get(pageId);
  const cached = await env.BOT_KV.get(`pt:${pageId}`);
  if (cached) { pageTokenCache.set(pageId, cached); return cached; }
  const data = await graph('GET', `${pageId}?fields=access_token`, env.META_GRAPH_ACCESS_TOKEN);
  if (!data.access_token) throw new Error(`sin access_token para la página ${pageId}`);
  pageTokenCache.set(pageId, data.access_token);
  await env.BOT_KV.put(`pt:${pageId}`, data.access_token, { expirationTtl: 86400 });
  return data.access_token;
}

async function aiAnswer(env, ev) {
  if (!env.GEMINI_API_KEY) return null;
  const prompt = `You are the friendly U.S. customer support assistant for ${ev.prod.name} by Ralf & Co. ` +
    `Answer in warm, natural U.S. English, max 2 short sentences, and end with this exact link: ${ev.prod.url}. ` +
    `Never promise discounts, medical results or delivery dates beyond these facts.\nFacts: ${ev.prod.facts}\n` +
    `Policies: free tracked U.S. shipping, 30-day guarantee, secure card checkout.\nCustomer message: "${ev.text}"`;
  try {
    const res = await fetch('https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent', {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-goog-api-key': env.GEMINI_API_KEY },
      body: JSON.stringify({ contents: [{ parts: [{ text: prompt }] }] }),
    });
    const data = await res.json();
    const txt = data?.candidates?.[0]?.content?.parts?.[0]?.text?.trim();
    return txt && txt.length > 10 ? txt : null;
  } catch { return null; }
}

async function act(env, ev, plan) {
  await new Promise((r) => setTimeout(r, plan.delayMs));
  const token = await pageToken(env, ev.prod.fb_page_id);
  const text = (plan.needsAi && (await aiAnswer(env, ev))) || plan.dmText;
  const pageMsgs = `${ev.prod.fb_page_id}/messages`;
  if (ev.commentId) {
    // Private Reply: 1 por comentario, dentro de 7 días (funciona igual para IG y FB vía la Página).
    await graph('POST', pageMsgs, token, { recipient: { comment_id: ev.commentId }, message: { text } });
    const pubPath = ev.channel === 'ig_comment' ? `${ev.commentId}/replies` : `${ev.commentId}/comments`;
    await graph('POST', pubPath, token, { message: plan.publicText }).catch((e) => console.log('respuesta publica fallo', e.message));
  } else {
    await graph('POST', pageMsgs, token, { recipient: { id: ev.sender }, messaging_type: 'RESPONSE', message: { text } });
  }
  console.log(JSON.stringify({ ok: true, product: ev.prod.id, channel: ev.channel, ai: plan.needsAi }));
}

async function handleWebhook(request, env, ctx) {
  const raw = await request.text();
  if (env.ALLOW_UNSIGNED !== '1') {
    if (!env.META_APP_SECRET) return json({ error: 'falta META_APP_SECRET' }, 500);
    if (!(await verifySignature(raw, request.headers.get('x-hub-signature-256'), env.META_APP_SECRET))) {
      return json({ error: 'firma invalida' }, 401);
    }
  }
  let payload;
  try { payload = JSON.parse(raw); } catch { return json({ error: 'json invalido' }, 400); }
  for (const ev of parseEvents(payload)) {
    const plan = await decide(ev, env.BOT_KV);
    console.log(JSON.stringify({ product: ev.prod.id, channel: ev.channel, text: ev.text.slice(0, 40), decision: plan.action, reason: plan.reason || '' }));
    if (plan.action === 'send') ctx.waitUntil(act(env, ev, plan).catch((e) => console.log('envio fallo', e.message)));
  }
  return new Response('EVENT_RECEIVED', { status: 200 }); // Meta exige 200 rápido
}

async function handleSetup(url, env) {
  if (!env.ADMIN_KEY || url.searchParams.get('key') !== env.ADMIN_KEY) return json({ error: 'clave incorrecta' }, 403);
  const report = [];
  for (const p of CATALOG) {
    try {
      const token = await pageToken(env, p.fb_page_id);
      await graph('POST', `${p.fb_page_id}/subscribed_apps?subscribed_fields=feed,messages`, token);
      report.push({ producto: p.name, pagina: p.fb_page_id, suscrita: true });
    } catch (e) {
      report.push({ producto: p.name, pagina: p.fb_page_id, suscrita: false, error: e.message });
    }
  }
  let permisos = null;
  try {
    const perms = await graph('GET', 'me/permissions', env.META_GRAPH_ACCESS_TOKEN);
    const granted = (perms.data || []).filter((x) => x.status === 'granted').map((x) => x.permission);
    const needed = ['pages_show_list', 'pages_manage_metadata', 'pages_messaging', 'pages_manage_engagement',
      'pages_read_engagement', 'pages_read_user_content', 'instagram_basic', 'instagram_manage_comments', 'instagram_manage_messages'];
    permisos = { faltan: needed.filter((x) => !granted.includes(x)), concedidos: granted };
  } catch (e) { permisos = { error: e.message }; }
  return json({ paginas: report, permisos });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === '/webhook' && request.method === 'GET') {
      const ok = url.searchParams.get('hub.mode') === 'subscribe' && env.META_VERIFY_TOKEN &&
        url.searchParams.get('hub.verify_token') === env.META_VERIFY_TOKEN;
      return ok ? new Response(url.searchParams.get('hub.challenge') || '', { status: 200 }) : new Response('Forbidden', { status: 403 });
    }
    if (url.pathname === '/webhook' && request.method === 'POST') return handleWebhook(request, env, ctx);
    if (url.pathname === '/setup') return handleSetup(url, env);
    if (url.pathname === '/health') {
      return json({ ok: true, productos: CATALOG.map((p) => p.name), token_meta: !!env.META_GRAPH_ACCESS_TOKEN,
        app_secret: !!env.META_APP_SECRET, verify_token: !!env.META_VERIFY_TOKEN, kv: !!env.BOT_KV, gemini: !!env.GEMINI_API_KEY });
    }
    return new Response('Ralf & Co. bot', { status: 200 });
  },
};
