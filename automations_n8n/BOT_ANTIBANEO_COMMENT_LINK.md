# Bot Anti-Baneo "Comment LINK → DM" — Ralf & Co. (9 productos)

Estrategia para videos cortos de 10 s: el video pide comentar **LINK**, el bot manda el enlace **por mensaje privado**, y el enlace público vive **solo en la bio**. Nunca se pegan enlaces crudos en comentarios públicos.

- Flujo n8n nuevo: `automations_n8n/flujo_bot_dm_ralf_and_co_v2_antibaneo.json` (se importa **apagado**).
- El flujo anterior `flujo_bot_dm_ralf_and_co.json` queda intacto como respaldo.
- **Versión 24/7 gratis con la PC apagada (recomendada):** `automations_cloudflare/bot_comment_link/` (Cloudflare Worker, mismas reglas). Pasos en su `README_DESPLIEGUE.md`.

## 1. Cómo funciona (paso a paso)

1. Alguien comenta en un Reel de Instagram o Facebook.
2. Meta avisa a n8n (webhook `ralf-co-meta-bot`).
3. El **Parser Anti-Baneo v2** decide si responde:
   - Solo si el comentario **pide el link** con palabra clara: `LINK`, `price`, `how much`, `where`, `buy`, `info`, `DM`, `precio`, `enlace`, `dónde`, `cuánto` (o dos señales suaves juntas, como "send me").
   - **No responde** a comentarios normales ("nice video"), ni a quejas o insultos (`scam`, `fake`, `refund`, `stop`, `estafa`, `never arrived`…): esos se revisan a mano en el inbox.
   - El producto se reconoce **solo por la cuenta** donde se comentó (ID de página FB / IG). Ya no se adivina el producto por palabras sueltas.
4. Espera **entre 25 y 90 s al azar** (pausa humana).
5. Manda el **DM privado** con el enlace (Private Reply de Meta) usando 1 de 3 textos que van rotando.
6. Contesta en público **sin enlace**: "Sent you a DM! 📩", "Check your inbox 📥"… (5 variantes).
7. Si alguien escribe una pregunta real por DM (más de 4 palabras), la contesta **Gemini** en 2 frases con las políticas reales de la tienda.

## 2. Frenos anti-baneo incluidos

| Freno | Valor |
|---|---|
| Enlaces en comentarios públicos | **0** (solo en DM y bio) |
| DMs por cuenta | máx. **25 por hora** y **150 por día** |
| Mismo usuario y producto | **1 enlace cada 7 días** (las preguntas por DM sí se contestan) |
| Mismo comentario | **1 sola respuesta** (Meta permite 1 Private Reply por comentario, dentro de 7 días) |
| Pausa antes de responder | **25–90 s** al azar |
| Textos | 3 variantes de DM + 5 de respuesta pública, rotando |
| Quejas / STOP | **nunca** se responden en automático |
| Si Meta rechaza un envío | el flujo sigue sin reintentar en bucle (`continueOnFail`) |

Probado con eventos simulados: "LINK", "How much?", "Precio?", "send me" → DM; "nice video", "this is a scam", comentario repetido → no responde; 40 "LINK" seguidos → se frena en el tope por hora.

## 3. YouTube Shorts (no hay DMs)

YouTube no permite mensajes privados. En los Shorts:
- Texto en pantalla y comentario fijado: `Link on our channel page 👆` (sin URL en comentarios).
- El enlace va en **la descripción del canal / enlaces del canal** y, cuando el canal lo permita, en el **"Video relacionado"** del Short apuntando a un video largo con el enlace.
- No responder comentarios con enlaces ni con el mismo texto repetido.

## 4. Antes de activarlo (lo que falta y solo puedes hacer tú)

1. ✅ **IDs de Meta cargados (2026-12-15):** los 9 productos ya tienen `fb_page_id` e `ig_user_id` reales de Meta Business Suite en el *Parser Anti-Baneo v2* y en `data/negocios.json` (`meta_ids`).
2. ✅ MagneGlide Pro ya tiene su `fb_page_id`.
3. **Tokens de Meta** en las variables de entorno de n8n: `META_TOKEN_<PRODUCTO>` (ej. `META_TOKEN_SPINERELIEF`) o uno general `META_GRAPH_ACCESS_TOKEN`, con permisos `instagram_manage_comments`, `instagram_manage_messages`, `pages_manage_engagement`, `pages_messaging`, `pages_read_engagement`.
4. `META_WEBHOOK_VERIFY_TOKEN` propio (no dejar el de ejemplo) y `GEMINI_API_KEY`.
5. En la app de Meta, suscribir el webhook a `comments` + `messages` (Instagram) y `feed` + `messages` (Página).
6. Importar el JSON en n8n → revisar → **Activar**. Desactivar el flujo viejo para que no respondan los dos.

## 5. Kit por producto (copiar y pegar)

### 🐾 SteamFur Pro™
- **Cuentas:** YouTube `@SteamFurPro` · Instagram `@steamfurpro` · Facebook `SteamFur Pro`
- **Enlace de bio (único lugar con el link):** `https://ralfandco.myshopify.com/products/steamfur-pro`
- **Texto en pantalla (segundo 7–10 del video):**
```text
Comment "LINK" 👇
```
- **Caption (IG / FB):**
```text
Shedding season? Watch this 👀
Comment "LINK" and I'll DM you where to get the SteamFur Pro 📩
Free U.S. shipping · link also in bio
```
- **Comentario fijado (sin enlace):**
```text
Comment "LINK" and we'll DM you the store page 📩 (or tap the link in our bio)
```
- **Bio:**
```text
🐾 Official SteamFur Pro · Free U.S. Shipping
Comment "LINK" on any video for the DM 👇
```

### 🦷 UltraSmile Pro™
- **Cuentas:** YouTube `@UltraSmilePro` · Instagram `@ultrasmilepro.us` · Facebook `UltraSmile Pro`
- **Enlace de bio (único lugar con el link):** `https://ralfandco.myshopify.com/products/prosmile-ultrasonic`
- **Texto en pantalla (segundo 7–10 del video):**
```text
Comment "LINK" 👇
```
- **Caption (IG / FB):**
```text
Tartar at home? Watch this 👀
Comment "LINK" and I'll DM you where to get the UltraSmile Pro 📩
Free U.S. shipping · link also in bio
```
- **Comentario fijado (sin enlace):**
```text
Comment "LINK" and we'll DM you the store page 📩 (or tap the link in our bio)
```
- **Bio:**
```text
🦷 Official UltraSmile Pro · Free U.S. Shipping
Comment "LINK" on any video for the DM 👇
```

### 🦴 SpineRelief Pro™
- **Cuentas:** YouTube `@SpineReliefProUS` · Instagram `@spinereliefpro.us` · Facebook `SpineRelief Pro`
- **Enlace de bio (único lugar con el link):** `https://ralfandco.myshopify.com/products/spinerelief-pro`
- **Texto en pantalla (segundo 7–10 del video):**
```text
Comment "LINK" 👇
```
- **Caption (IG / FB):**
```text
Lower back tight after work? 👀
Comment "LINK" and I'll DM you where to get the SpineRelief Pro 📩
Free U.S. shipping · link also in bio
```
- **Comentario fijado (sin enlace):**
```text
Comment "LINK" and we'll DM you the store page 📩 (or tap the link in our bio)
```
- **Bio:**
```text
🦴 Official SpineRelief Pro · Free U.S. Shipping
Comment "LINK" on any video for the DM 👇
```

### 🌪️ AeroForce X3™
- **Cuentas:** YouTube `@AeroForceX3` · Instagram `@aeroforcex3.us` · Facebook `AeroForce X3`
- **Enlace de bio (único lugar con el link):** `https://ralfandco.myshopify.com/products/aeroforce-x3`
- **Texto en pantalla (segundo 7–10 del video):**
```text
Comment "LINK" 👇
```
- **Caption (IG / FB):**
```text
Dusty keyboard? Watch this 👀
Comment "LINK" and I'll DM you where to get the AeroForce X3 📩
Free U.S. shipping · link also in bio
```
- **Comentario fijado (sin enlace):**
```text
Comment "LINK" and we'll DM you the store page 📩 (or tap the link in our bio)
```
- **Bio:**
```text
🌪️ Official AeroForce X3 · Free U.S. Shipping
Comment "LINK" on any video for the DM 👇
```

### 👶 BabyHalo Pro™
- **Cuentas:** YouTube `@BabyHaloPro` · Instagram `@babyhalopro.us` · Facebook `BabyHalo Pro`
- **Enlace de bio (único lugar con el link):** `https://ralfandco.myshopify.com/products/babyhalo-pro`
- **Texto en pantalla (segundo 7–10 del video):**
```text
Comment "LINK" 👇
```
- **Caption (IG / FB):**
```text
Scared to cut baby nails? 👀
Comment "LINK" and I'll DM you where to get the BabyHalo Pro 📩
Free U.S. shipping · link also in bio
```
- **Comentario fijado (sin enlace):**
```text
Comment "LINK" and we'll DM you the store page 📩 (or tap the link in our bio)
```
- **Bio:**
```text
👶 Official BabyHalo Pro · Free U.S. Shipping
Comment "LINK" on any video for the DM 👇
```

### 🧶 LuxeWeave Pro™
- **Cuentas:** YouTube `@LuxeWeavePro` · Instagram `@luxeweavepro.us` · Facebook `LuxeWeave Pro`
- **Enlace de bio (único lugar con el link):** `https://ralfandco.myshopify.com/products/luxeweave-pro`
- **Texto en pantalla (segundo 7–10 del video):**
```text
Comment "LINK" 👇
```
- **Caption (IG / FB):**
```text
Pilled sweater? Watch this 👀
Comment "LINK" and I'll DM you where to get the LuxeWeave Pro 📩
Free U.S. shipping · link also in bio
```
- **Comentario fijado (sin enlace):**
```text
Comment "LINK" and we'll DM you the store page 📩 (or tap the link in our bio)
```
- **Bio:**
```text
🧶 Official LuxeWeave Pro · Free U.S. Shipping
Comment "LINK" on any video for the DM 👇
```

### 🌿 SolarFirefly Pro™
- **Cuentas:** YouTube `@SolarFireflyPro` · Instagram `@solarfireflypro.us` · Facebook `SolarFirefly Pro`
- **Enlace de bio (único lugar con el link):** `https://ralfandco.myshopify.com/products/solarfirefly-pro`
- **Texto en pantalla (segundo 7–10 del video):**
```text
Comment "LINK" 👇
```
- **Caption (IG / FB):**
```text
Boring yard at night? 👀
Comment "LINK" and I'll DM you where to get the SolarFirefly Pro 📩
Free U.S. shipping · link also in bio
```
- **Comentario fijado (sin enlace):**
```text
Comment "LINK" and we'll DM you the store page 📩 (or tap the link in our bio)
```
- **Bio:**
```text
🌿 Official SolarFirefly Pro · Free U.S. Shipping
Comment "LINK" on any video for the DM 👇
```

### 🪟 MagneGlide Pro™
- **Cuentas:** YouTube `@MagneGlidePro` · Instagram `@magneglidepro.us` · Facebook `MagneGlide Pro`
- **Enlace de bio (único lugar con el link):** `https://ralfandco.myshopify.com/products/magneglide-pro`
- **Texto en pantalla (segundo 7–10 del video):**
```text
Comment "LINK" 👇
```
- **Caption (IG / FB):**
```text
Outside of the window too? 👀
Comment "LINK" and I'll DM you where to get the MagneGlide Pro 📩
Free U.S. shipping · link also in bio
```
- **Comentario fijado (sin enlace):**
```text
Comment "LINK" and we'll DM you the store page 📩 (or tap the link in our bio)
```
- **Bio:**
```text
🪟 Official MagneGlide Pro · Free U.S. Shipping
Comment "LINK" on any video for the DM 👇
```

### 🥗 RapidDice Pro™
- **Cuentas:** YouTube `@RapidDicePro` · Instagram `@rapiddicepro.us` · Facebook `RapidDice Pro`
- **Enlace de bio (único lugar con el link):** `https://ralfandco.myshopify.com/products/rapiddice-pro`
- **Texto en pantalla (segundo 7–10 del video):**
```text
Comment "LINK" 👇
```
- **Caption (IG / FB):**
```text
Chopping takes forever? 👀
Comment "LINK" and I'll DM you where to get the RapidDice Pro 📩
Free U.S. shipping · link also in bio
```
- **Comentario fijado (sin enlace):**
```text
Comment "LINK" and we'll DM you the store page 📩 (or tap the link in our bio)
```
- **Bio:**
```text
🥗 Official RapidDice Pro · Free U.S. Shipping
Comment "LINK" on any video for the DM 👇
```

## 6. Reglas de oro

- Publicar el mismo video en las 3 redes con captions **distintos** (no copiar/pegar idéntico).
- No prometer descuentos ni resultados médicos que la tienda no muestre.
- No dar like, seguir o comentar en masa desde estas cuentas.
- Revisar el inbox 1 vez al día: lo que el bot no contesta (quejas, preguntas raras) lo contestas tú.
