# Bot "Comment LINK → DM" 24/7 gratis (Cloudflare Workers)

El mismo bot anti-baneo v2 (palabra clave, 1 link por persona cada 7 días, tope 25/h y 150/día, textos rotados,
quejas a revisión humana, cero enlaces en público) corriendo en Cloudflare: **funciona con la PC apagada** y es gratis.

- Código: `src/worker.js` (servidor) · `src/logic.js` (reglas) · `src/catalog.js` (9 productos, generado desde `data/negocios.json`).
- Producto nuevo: agrégalo a `data/negocios.json` con su `meta_ids` → `python generar_catalogo.py` → `npx wrangler deploy`.
- Pruebas locales sin internet: `node --test test/bot.test.js` (7 pruebas con Meta simulada).

## Límites del plan gratis (suficiente para empezar)
| Recurso | Gratis | Uso del bot |
|---|---|---|
| Peticiones | 100,000/día | 1 por comentario o DM |
| Escrituras KV | 1,000/día | 3 por DM enviado → **~330 DMs/día entre las 9 cuentas** |
| Trabajo tras responder | ~30 s | pausa humana de 8–25 s (no 25–90 s como en n8n) |

## Paso 1 — Token de Meta para RESPONDER (distinto al de leer métricas)
El token de GitHub Actions (`pages_show_list`, `pages_read_engagement`, `read_insights`, `instagram_basic`,
`instagram_manage_insights`) sirve para **leer**. Para **mandar DMs y responder** hacen falta además:
```text
pages_manage_metadata, pages_messaging, pages_manage_engagement, pages_read_user_content, instagram_manage_comments, instagram_manage_messages
```
Genera un token de usuario de larga duración con todos esos permisos (Explorador de la API Graph → tu app → marcar permisos → generar → extender).
En cada cuenta de Instagram: app de Instagram → Configuración → Mensajes → Herramientas conectadas → **Permitir acceso a los mensajes**.

## Paso 2 — Publicar el Worker (una sola vez, desde la PC)
Abre PowerShell en esta carpeta (`multi_account_hub\automations_cloudflare\bot_comment_link`) y corre uno por uno:
```powershell
npx wrangler login
```
```powershell
npx wrangler kv namespace create BOT_KV
```
Copia el `id` que imprime y pégalo en `wrangler.toml` (línea `id = "PEGAR_ID_DE_KV"`). Luego los secretos (cada comando te pide pegar el valor):
```powershell
npx wrangler secret put META_GRAPH_ACCESS_TOKEN
```
```powershell
npx wrangler secret put META_APP_SECRET
```
```powershell
npx wrangler secret put META_VERIFY_TOKEN
```
```powershell
npx wrangler secret put ADMIN_KEY
```
```powershell
npx wrangler deploy
```
- `META_APP_SECRET`: developers.facebook.com → tu app → Configuración → Básica → Clave secreta de la app.
- `META_VERIFY_TOKEN` y `ADMIN_KEY`: inventa dos frases largas tuyas (no las compartas).
- Opcional, para contestar preguntas con IA: `npx wrangler secret put GEMINI_API_KEY`.

Al final te da una dirección tipo `https://ralf-co-bot.<tu-subdominio>.workers.dev`. Ábrela con `/health` al final: debe decir 9 productos y `true` en token, app_secret, verify_token y kv.

## Paso 3 — Conectar Meta al Worker
1. developers.facebook.com → tu app → **Webhooks**.
2. Objeto **Page**: URL de devolución `https://ralf-co-bot.<tu-subdominio>.workers.dev/webhook`, token de verificación = tu `META_VERIFY_TOKEN` → Verificar → suscribir **feed** y **messages**.
3. Objeto **Instagram**: misma URL y token → suscribir **comments** y **messages**.
4. Abre en el navegador `https://ralf-co-bot.<tu-subdominio>.workers.dev/setup?key=TU_ADMIN_KEY`. Suscribe las 9 Páginas a la app y te muestra si **falta algún permiso** (`"faltan": []` = todo bien).
5. Si tenías el flujo de n8n activo, apágalo para que no respondan dos bots.

## Paso 4 — Probarlo comentando "LINK"
1. Mientras la app esté en **modo Desarrollo**, Meta solo avisa de comentarios de personas con rol en la app. Usa tu cuenta personal de Facebook/Instagram (administrador de la app) — **no** la cuenta del producto, porque el bot ignora a la propia página.
2. Abre un Reel de, por ejemplo, SpineRelief Pro (`@spinereliefpro.us` o la Página de Facebook) y comenta:
   ```text
   LINK
   ```
3. En 8–25 segundos debe llegarte un DM con el enlace de la tienda y aparecer una respuesta pública tipo "Sent you a DM! 📩".
4. Para ver qué decidió el bot en vivo, en la PC:
   ```powershell
   npx wrangler tail
   ```
   Verás líneas como `"decision":"send"` o `"decision":"skip","reason":"comentario_normal"`.
5. Repite "LINK" con la misma cuenta: **no** debe responder (1 link cada 7 días). Comenta "nice video": tampoco.

## Paso 5 — Para clientes reales
Con la app en Desarrollo solo funciona para ti y tus testers. Para que responda a cualquier persona, Meta pide **Revisión de la app**
(Acceso avanzado) para `pages_messaging`, `instagram_manage_messages`, `instagram_manage_comments` y `pages_manage_engagement`, y luego pasar la app a **Modo en vivo**.
