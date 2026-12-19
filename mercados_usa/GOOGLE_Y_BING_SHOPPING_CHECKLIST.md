# Google Merchant Center & Bing Shopping Gratis — Checklist `Ralf & Co.`

> **Objetivo:** Aparecer en los **Listados Gratuitos (Free Listings)** de Google Shopping y Microsoft/Bing Shopping para compradores en EE. UU. con intención de compra alta (sin depender de Amazon ni pagar pauta).
> **Estado:** Requisitos Shopify auditados en Fase 4 · **Pendiente humano:** Login/verificación de cuenta en Google Merchant Center y Microsoft Merchant Center.

## 1. Requisitos de Tienda Shopify (Auditados en Fase 4)
- [x] **Guest checkout** habilitado (sin forzar registro).
- [x] **Idioma inglés** en Checkout y storefront `/en-us`.
- [x] **Envío gratis claro** (`Free Tracked U.S. Shipping`, `10–19 days` / `8–14 business days`, `$0.00`).
- [x] **Teléfono opcional** en checkout.
- [x] **Políticas públicas visibles en el footer:** `Privacy policy`, `Refund policy`, `Terms of service`, `Shipping policy`, `Contact information`, `Legal notice`.
- [x] **Correo de soporte público:** `ralfandco.support@gmail.com` (sin correos personales).
- [x] **Aislamiento anti-baneo:** `0` enlaces a redes sociales en la tienda principal.
- [ ] **Verificar pantalla externa de Wompi:** confirmar al hacer prueba real de `$1.00 USD` que al comprador de EE. UU. no le aparezcan opciones confusas locales (`Chivo Wallet` / `Puntos Agrícola`).
- [ ] **Alineación de stock en Shopify:** igualar `AeroForce X3™` y `SteamFur Pro™` con el stock real del proveedor antes de enviar el feed.

## 2. Google Merchant Center (Free Listings) — Pasos Humanos
1. Iniciar sesión en `merchants.google.com` con `ralfandco.support@gmail.com` (pendiente login humano).
2. Instalar/conectar la app oficial **Google & YouTube** en Shopify Admin (o subir feed limpio XML/CSV con `id`, `title`, `description`, `link` con `?utm_source=google_shopping&utm_medium=free_listing`, `image_link`, `price`, `availability`, `condition=new`, `shipping=US::Free:0.00 USD`).
3. Activar únicamente **Free listings (Listados gratuitos)** — mantener anuncios pagados OFF hasta validar primeras ventas orgánicas.
4. Confirmar que **no** haya advertencias de *"Misrepresentation"*: dirección física/legal coherente, tiempos reales de envío (`10–19 days`), fotos limpias sin texto promocional encima.

## 3. Microsoft / Bing Shopping Gratis — Pasos Humanos
1. Crear cuenta en `ads.microsoft.com` → **Microsoft Merchant Center** (pendiente login humano).
2. Elegir **"Import from Google Merchant Center"** (ahorra el 90 % del trabajo y mantiene precios/stock sincronizados automáticamente).
3. Agregar `utm_source=bing_shopping&utm_medium=free_listing` o dejar seguimiento automático por etiqueta.
4. Registrar métricas semanales en `multi_account_hub/data/negocios.json` dentro del nuevo bloque `mercados_usa` (`pinterest`, `google_shopping`, `bing_shopping`).
