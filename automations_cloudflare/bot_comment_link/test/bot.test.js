import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import worker from '../src/worker.js';
import { CATALOG } from '../src/catalog.js';

const SPINE = CATALOG.find((p) => p.id === 'spinerelief-pro');
const SECRET = 'app_secret_test';

function makeEnv() {
  const store = new Map();
  return {
    META_GRAPH_ACCESS_TOKEN: 'USER_TOKEN', META_APP_SECRET: SECRET, META_VERIFY_TOKEN: 'verifyme', ADMIN_KEY: 'adm',
    BOT_KV: { store, get: async (k) => store.get(k) ?? null, put: async (k, v) => { store.set(k, v); } },
  };
}
function sign(body) { return 'sha256=' + createHmac('sha256', SECRET).update(body).digest('hex'); }
function req(payload, signed = true) {
  const body = JSON.stringify(payload);
  return new Request('https://bot.test/webhook', { method: 'POST', body, headers: signed ? { 'x-hub-signature-256': sign(body) } : {} });
}
const fbComment = (id, from, msg, page = SPINE.fb_page_id) => ({ object: 'page', entry: [{ id: page, changes: [{ field: 'feed', value: { item: 'comment', verb: 'add', comment_id: id, from: { id: from }, message: msg } }] }] });
const igComment = (id, from, text) => ({ object: 'instagram', entry: [{ id: SPINE.ig_user_id, changes: [{ field: 'comments', value: { id, from: { id: from }, text } }] }] });

let calls;
globalThis.setTimeout = ((orig) => (fn, ms) => orig(fn, 0))(globalThis.setTimeout); // sin esperas reales en el test
globalThis.fetch = async (url, init = {}) => {
  calls.push({ url: String(url), method: init.method || 'GET', body: init.body ? JSON.parse(init.body) : null, auth: init.headers?.Authorization });
  if (String(url).includes('fields=access_token')) return new Response(JSON.stringify({ access_token: 'PAGE_TOKEN' }));
  return new Response(JSON.stringify({ ok: true }));
};
async function run(env, request) {
  const pending = [];
  const res = await worker.fetch(request, env, { waitUntil: (p) => pending.push(p) });
  await Promise.all(pending);
  return res;
}

test('verificación del webhook de Meta', async () => {
  const env = makeEnv();
  const ok = await worker.fetch(new Request('https://bot.test/webhook?hub.mode=subscribe&hub.verify_token=verifyme&hub.challenge=123'), env, {});
  assert.equal(await ok.text(), '123');
  const bad = await worker.fetch(new Request('https://bot.test/webhook?hub.mode=subscribe&hub.verify_token=x&hub.challenge=123'), env, {});
  assert.equal(bad.status, 403);
});

test('rechaza peticiones sin firma de Meta', async () => {
  calls = [];
  const res = await run(makeEnv(), req(fbComment('c0', 'u0', 'LINK'), false));
  assert.equal(res.status, 401);
  assert.equal(calls.length, 0);
});

test('comentario LINK en FB -> DM privado con enlace + respuesta pública sin enlace', async () => {
  calls = []; const env = makeEnv();
  const res = await run(env, req(fbComment('c1', 'u1', 'LINK')));
  assert.equal(res.status, 200);
  const dm = calls.find((c) => c.url.endsWith(`${SPINE.fb_page_id}/messages`));
  assert.deepEqual(dm.body.recipient, { comment_id: 'c1' });
  assert.ok(dm.body.message.text.includes(SPINE.url));
  assert.equal(dm.auth, 'Bearer PAGE_TOKEN');
  const pub = calls.find((c) => c.url.endsWith('c1/comments'));
  assert.ok(pub && !/https?:/.test(pub.body.message), 'la respuesta pública no lleva enlace');
});

test('comentario LINK en IG usa replies y la misma página', async () => {
  calls = []; const env = makeEnv();
  await run(env, req(igComment('ig1', 'u9', 'link please')));
  assert.ok(calls.some((c) => c.url.endsWith(`${SPINE.fb_page_id}/messages`)));
  assert.ok(calls.some((c) => c.url.endsWith('ig1/replies')));
});

test('no responde: comentario normal, queja, repetido, cuenta desconocida', async () => {
  calls = []; const env = makeEnv();
  await run(env, req(fbComment('a', 'u2', 'nice video')));
  await run(env, req(fbComment('b', 'u3', 'this is a scam')));
  await run(env, req(fbComment('c', 'u4', 'Precio?')));
  const before = calls.filter((c) => c.method === 'POST').length;
  await run(env, req(fbComment('d', 'u4', 'link'))); // mismo usuario, mismo producto, < 7 días
  await run(env, req(fbComment('e', 'u5', 'link', '000000')));
  assert.equal(calls.filter((c) => c.method === 'POST').length, before);
  assert.equal(before, 2); // solo "Precio?" -> DM + respuesta pública
});

test('tope de 25 DMs por hora por cuenta', async () => {
  calls = []; const env = makeEnv();
  for (let i = 0; i < 40; i++) await run(env, req(fbComment('h' + i, 'hu' + i, 'LINK')));
  const dms = calls.filter((c) => c.method === 'POST' && c.url.endsWith('/messages')).length;
  assert.equal(dms, 25);
});

test('/health no expone secretos', async () => {
  const res = await worker.fetch(new Request('https://bot.test/health'), makeEnv(), {});
  const txt = await res.text();
  assert.ok(!txt.includes('USER_TOKEN') && !txt.includes(SECRET));
  assert.equal(JSON.parse(txt).productos.length, 9);
});
