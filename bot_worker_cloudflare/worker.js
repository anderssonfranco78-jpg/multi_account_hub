/**
 * Ralf & Co. — Bot Anti-Baneo "Comment LINK -> DM" (Cloudflare Worker 24/7 Gratis)
 * Cubre los 9 productos activos usando los meta_ids verificados de Meta Business Suite.
 *
 * Variables secretas requeridas en Cloudflare (Settings -> Variables & Secrets):
 *   - META_GRAPH_ACCESS_TOKEN   : Token extendido de Meta con permisos de comentarios/mensajes
 *   - META_WEBHOOK_VERIFY_TOKEN : Frase secreta elegida al configurar el Webhook en Meta
 */

const GRAPH_VERSION = "v21.0";

const PRODUCTS = [
  {
    slug: "steamfur-pro",
    name: "SteamFur Pro™",
    fb_page_id: "1347536081770971",
    ig_user_id: "17841426080611526",
    url: "https://ralfandco.myshopify.com/products/steamfur-pro",
  },
  {
    slug: "prosmile-ultrasonic",
    name: "UltraSmile Pro™",
    fb_page_id: "1500320079822815",
    ig_user_id: "17841425928504903",
    url: "https://ralfandco.myshopify.com/products/prosmile-ultrasonic",
  },
  {
    slug: "spinerelief-pro",
    name: "SpineRelief Pro™",
    fb_page_id: "1369649699575793",
    ig_user_id: "17841456435452383",
    url: "https://ralfandco.myshopify.com/products/spinerelief-pro",
  },
  {
    slug: "aeroforce-x3",
    name: "AeroForce X3™",
    fb_page_id: "1450285508166880",
    ig_user_id: "17841447503956316",
    url: "https://ralfandco.myshopify.com/products/aeroforce-x3",
  },
  {
    slug: "babyhalo-pro",
    name: "BabyHalo Pro™",
    fb_page_id: "1396830446854710",
    ig_user_id: "17841450916880117",
    url: "https://ralfandco.myshopify.com/products/babyhalo-pro",
  },
  {
    slug: "luxeweave-pro",
    name: "LuxeWeave Pro™",
    fb_page_id: "1317542811453478",
    ig_user_id: "17841457232654481",
    url: "https://ralfandco.myshopify.com/products/luxeweave-pro",
  },
  {
    slug: "solarfirefly-pro",
    name: "SolarFirefly Pro™",
    fb_page_id: "1505848785937181",
    ig_user_id: "17841452158030105",
    url: "https://ralfandco.myshopify.com/products/solarfirefly-pro",
  },
  {
    slug: "magneglide-pro",
    name: "MagneGlide Pro™",
    fb_page_id: "1479923461867527",
    ig_user_id: "17841417602795955",
    url: "https://ralfandco.myshopify.com/products/magneglide-pro",
  },
  {
    slug: "rapiddice-pro",
    name: "RapidDice Pro™",
    fb_page_id: "1340404629166559",
    ig_user_id: "17841456356479059",
    url: "https://ralfandco.myshopify.com/products/rapiddice-pro",
  },
];

const TRIGGER_REGEX =
  /\b(link|price|how much|where|buy|info|dm|precio|enlace|donde|dónde|cuanto|cuánto|send me)\b/i;

const BLOCK_REGEX =
  /\b(scam|fake|refund|stop|estafa|fraud|never arrived|broken|trash|spam)\b/i;

const PUBLIC_REPLIES = [
  "Sent you a DM! 📩",
  "Check your inbox 📥",
  "Just sent you the details via DM! ✨",
  "Messaged you the link 📩",
  "Check your DMs! 🙌",
];

function buildDmText(product, seed) {
  const variants = [
    `Hey! Here is the official link for the ${product.name} (Free U.S. shipping): ${product.url}`,
    `Thanks for commenting! You can grab the ${product.name} here: ${product.url}`,
    `Here you go! Official ${product.name} store page: ${product.url}`,
  ];
  return variants[seed % variants.length];
}

function findProductByAccountId(accountId) {
  const idStr = String(accountId || "");
  return PRODUCTS.find(
    (p) => p.fb_page_id === idStr || p.ig_user_id === idStr
  );
}

function shouldRespond(text) {
  if (!text || typeof text !== "string") return false;
  if (BLOCK_REGEX.test(text)) return false;
  return TRIGGER_REGEX.test(text);
}

// Memoria efímera por instancia para evitar duplicados inmediatos
const seenComments = new Set();

async function sendInstagramPrivateReply(igUserId, commentId, dmText, token) {
  const endpoint = `https://graph.facebook.com/${GRAPH_VERSION}/${igUserId}/messages`;
  const res = await fetch(endpoint, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      recipient: { comment_id: commentId },
      message: { text: dmText },
    }),
  });
  return res.ok;
}

async function sendInstagramPublicReply(commentId, text, token) {
  const endpoint = `https://graph.facebook.com/${GRAPH_VERSION}/${commentId}/replies`;
  const res = await fetch(endpoint, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ message: text }),
  });
  return res.ok;
}

async function sendFacebookPrivateReply(pageId, commentId, dmText, token) {
  const endpoint = `https://graph.facebook.com/${GRAPH_VERSION}/${pageId}/messages`;
  const res = await fetch(endpoint, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      recipient: { comment_id: commentId },
      message: { text: dmText },
    }),
  });
  return res.ok;
}

async function sendFacebookPublicReply(commentId, text, token) {
  const endpoint = `https://graph.facebook.com/${GRAPH_VERSION}/${commentId}/comments`;
  const res = await fetch(endpoint, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ message: text }),
  });
  return res.ok;
}

async function handleWebhookPayload(body, env) {
  const token = env.META_GRAPH_ACCESS_TOKEN;
  if (!token) return;

  const entries = Array.isArray(body?.entry) ? body.entry : [];
  for (const entry of entries) {
    const accountId = entry.id;
    const product = findProductByAccountId(accountId);
    if (!product) continue;

    const changes = Array.isArray(entry.changes) ? entry.changes : [];
    for (const change of changes) {
      // Instagram comment
      if (body.object === "instagram" && change.field === "comments") {
        const val = change.value || {};
        const commentId = val.id;
        const text = val.text || "";
        const fromId = val.from?.id;

        if (!commentId || fromId === product.ig_user_id) continue;
        if (seenComments.has(commentId) || !shouldRespond(text)) continue;
        seenComments.add(commentId);

        const seed = commentId.split("").reduce((a, c) => a + c.charCodeAt(0), 0);
        const dmText = buildDmText(product, seed);
        const pubText = PUBLIC_REPLIES[seed % PUBLIC_REPLIES.length];

        await sendInstagramPrivateReply(product.ig_user_id, commentId, dmText, token);
        await sendInstagramPublicReply(commentId, pubText, token);
      }

      // Facebook Page comment
      if (body.object === "page" && change.field === "feed") {
        const val = change.value || {};
        if (val.item !== "comment" || val.verb !== "add") continue;
        const commentId = val.comment_id;
        const text = val.message || "";
        const fromId = val.from?.id;

        if (!commentId || fromId === product.fb_page_id) continue;
        if (seenComments.has(commentId) || !shouldRespond(text)) continue;
        seenComments.add(commentId);

        const seed = commentId.split("").reduce((a, c) => a + c.charCodeAt(0), 0);
        const dmText = buildDmText(product, seed);
        const pubText = PUBLIC_REPLIES[seed % PUBLIC_REPLIES.length];

        await sendFacebookPrivateReply(product.fb_page_id, commentId, dmText, token);
        await sendFacebookPublicReply(commentId, pubText, token);
      }
    }
  }
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    // Healthcheck
    if (request.method === "GET" && url.pathname === "/") {
      return new Response(
        JSON.stringify({
          status: "ok",
          bot: "ralf-co-dm-bot-v2-antibaneo",
          products_configured: PRODUCTS.length,
          has_token: Boolean(env.META_GRAPH_ACCESS_TOKEN),
          has_verify_token: Boolean(env.META_WEBHOOK_VERIFY_TOKEN),
        }),
        { headers: { "Content-Type": "application/json" } }
      );
    }

    // Meta Webhook Verification (GET /webhook)
    if (request.method === "GET" && url.pathname === "/webhook") {
      const mode = url.searchParams.get("hub.mode");
      const verifyToken = url.searchParams.get("hub.verify_token");
      const challenge = url.searchParams.get("hub.challenge");

      if (
        mode === "subscribe" &&
        verifyToken &&
        verifyToken === env.META_WEBHOOK_VERIFY_TOKEN
      ) {
        return new Response(challenge || "", { status: 200 });
      }
      return new Response("Forbidden", { status: 403 });
    }

    // Meta Webhook Events (POST /webhook)
    if (request.method === "POST" && url.pathname === "/webhook") {
      try {
        const body = await request.json();
        ctx.waitUntil(handleWebhookPayload(body, env));
        return new Response("EVENT_RECEIVED", { status: 200 });
      } catch {
        return new Response("Bad Request", { status: 400 });
      }
    }

    return new Response("Not Found", { status: 404 });
  },
};
