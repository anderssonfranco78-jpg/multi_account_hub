// Lógica anti-baneo v2 (misma regla que el flujo n8n), sin dependencias: se prueba con Node.
import { CATALOG } from './catalog.js';

export const LIMITS = { perHour: 25, perDay: 150, userCooldownDays: 7 };

const STRONG = ['link', 'links', 'lnk', 'price', 'how much', 'where', 'buy', 'info', 'dm',
  'precio', 'enlace', 'donde', 'dónde', 'cuanto', 'cuánto'];
const WEAK = ['want', 'need', 'shop', 'details', 'send', 'me', 'quiero'];
const BLOCK = ['scam', 'fake', 'fraud', 'refund', 'chargeback', 'lawsuit', 'report', 'stop',
  'unsubscribe', 'spam', 'estafa', 'reembolso', 'denuncia', 'never arrived', "didn't arrive", 'not received'];

export const DM_VARIANTS = [
  (p) => `Hey! 👋 Here's the link you asked for — ${p.name} (${p.price}, free U.S. shipping): ${p.url}`,
  (p) => `Hi there! As promised, this is where you can get the ${p.name}: ${p.url} 🙌 Any question, just reply here.`,
  (p) => `Thanks for your comment! 😊 Here's the ${p.name} page with all the details: ${p.url}`,
];
export const PUBLIC_VARIANTS = ['Sent you a DM! 📩', 'Just messaged you 💬', 'Check your inbox 📥', 'DM sent! 🙌', 'Sent it your way 📩'];

const escapeRe = (w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
export const hasWord = (txt, w) => new RegExp('(^|[^a-záéíóúñ])' + escapeRe(w) + '([^a-záéíóúñ]|$)', 'i').test(txt);
export const isTrigger = (txt) => STRONG.some((w) => hasWord(txt, w)) || WEAK.filter((w) => hasWord(txt, w)).length >= 2;
export const isBlocked = (txt) => BLOCK.some((w) => txt.includes(w));
export const pick = (arr, seed) => arr[Math.abs([...String(seed)].reduce((a, c) => (a * 31 + c.charCodeAt(0)) | 0, 7)) % arr.length];

export function productForAccount(accountId) {
  const id = String(accountId || '');
  return CATALOG.find((p) => p.fb_page_id === id || p.ig_user_id === id) || null;
}

/** Turns a Meta webhook payload into candidate actions (no I/O). */
export function parseEvents(payload) {
  const out = [];
  const objectType = payload?.object || '';
  for (const entry of payload?.entry || []) {
    const accountId = String(entry.id || '');
    const prod = productForAccount(accountId);
    if (!prod) continue; // cuenta desconocida: nunca adivinar el producto
    for (const ch of entry.changes || []) {
      const v = ch.value || {};
      if (objectType === 'instagram' && ch.field === 'comments') {
        const sender = String(v.from?.id || '');
        if (!v.id || !sender || sender === accountId || sender === prod.ig_user_id) continue;
        out.push({ channel: 'ig_comment', prod, accountId, commentId: String(v.id), sender, text: String(v.text || '').trim() });
      } else if (objectType === 'page' && ch.field === 'feed' && v.item === 'comment' && v.verb === 'add') {
        const sender = String(v.from?.id || '');
        if (!v.comment_id || !sender || sender === accountId || sender === prod.fb_page_id) continue;
        out.push({ channel: 'fb_comment', prod, accountId, commentId: String(v.comment_id), sender, text: String(v.message || '').trim() });
      }
    }
    for (const ev of entry.messaging || []) {
      if (ev.message?.is_echo || !ev.message?.text) continue;
      const sender = String(ev.sender?.id || '');
      if (!sender || sender === accountId) continue;
      out.push({ channel: objectType === 'instagram' ? 'ig_dm' : 'fb_dm', prod, accountId, commentId: '', sender, text: String(ev.message.text).trim() });
    }
  }
  return out;
}

const hourKey = (now) => new Date(now).toISOString().slice(0, 13).replace(/\D/g, '');
const dayKey = (now) => new Date(now).toISOString().slice(0, 10).replace(/\D/g, '');

/**
 * Applies the anti-ban rules. `kv` = { get(key), put(key, value, {expirationTtl}) } (Cloudflare KV shape).
 * KV writes per sent DM: 3 (user cooldown + hour counter + day counter). Ignored comments cost 0 writes.
 */
export async function decide(ev, kv, now = Date.now()) {
  const textLower = ev.text.toLowerCase();
  if (!ev.text) return { action: 'skip', reason: 'vacio' };
  if (isBlocked(textLower)) return { action: 'skip', reason: 'queja_revision_humana' };
  const isComment = ev.channel.endsWith('_comment');
  const trigger = isTrigger(textLower);
  if (isComment && !trigger) return { action: 'skip', reason: 'comentario_normal' };
  const needsAi = !isComment && !trigger && ev.text.split(/\s+/).length > 4;

  const userKey = `u:${ev.prod.id}:${ev.sender}`;
  if (!needsAi && (await kv.get(userKey))) return { action: 'skip', reason: 'ya_recibio_link_7d' };
  const hKey = `h:${ev.accountId}:${hourKey(now)}`;
  const dKey = `d:${ev.accountId}:${dayKey(now)}`;
  const [h, d] = await Promise.all([kv.get(hKey), kv.get(dKey)]);
  if (Number(h || 0) >= LIMITS.perHour) return { action: 'skip', reason: 'tope_hora' };
  if (Number(d || 0) >= LIMITS.perDay) return { action: 'skip', reason: 'tope_dia' };

  const writes = [
    kv.put(hKey, String(Number(h || 0) + 1), { expirationTtl: 7200 }),
    kv.put(dKey, String(Number(d || 0) + 1), { expirationTtl: 172800 }),
  ];
  if (!needsAi) writes.push(kv.put(userKey, '1', { expirationTtl: LIMITS.userCooldownDays * 86400 }));
  await Promise.all(writes);

  const seed = ev.commentId || ev.sender;
  return {
    action: 'send',
    needsAi,
    dmText: pick(DM_VARIANTS, seed)(ev.prod),
    publicText: isComment ? pick(PUBLIC_VARIANTS, seed + 'p') : '',
    // Cloudflare Free: el trabajo tras responder a Meta dura máx. ~30 s -> pausa humana 8-25 s.
    delayMs: 8000 + Math.floor(Math.random() * 17000),
  };
}
