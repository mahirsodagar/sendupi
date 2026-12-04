# SendUPI API Reference

SendUPI exposes a small HTTP API for building UPI payment links and QR codes from your own app, without using the built-in web pages. No authentication, no API key, no server-side storage. Every response is computed from the request.

Base URL in the examples below is `https://your-host`. Replace it with wherever you deploy SendUPI (for local development, `http://localhost:5000`).

## Contents

- [Quick start](#quick-start)
- [CORS](#cors)
- [Conventions](#conventions)
- [Endpoints](#endpoints)
  - [GET/POST /api/link](#getpost-apilink)
  - [GET /api/validate](#get-apivalidate)
  - [GET /qr/{upi_id}[/{amount}][.png|.svg]](#get-qrupi_idamountpngsvg)
  - [GET /healthz](#get-healthz)
- [Errors](#errors)
- [Validation rules](#validation-rules)
- [Client examples](#client-examples)
- [Configuration](#configuration)

---

## Quick start

```sh
curl "https://your-host/api/link?pa=shop@ybl&am=250&tn=Order+42"
```

```json
{
  "ok": true,
  "upi_id": "shop@ybl",
  "amount": 250.0,
  "currency": "INR",
  "payee_name": "SendUPI",
  "note": "Order 42",
  "upi_uri": "upi://pay?pa=shop%40ybl&pn=SendUPI&cu=INR&am=250.00&tn=Order+42",
  "page_url": "https://your-host/shop@ybl/250.00?tn=Order+42",
  "qr_png_url": "https://your-host/qr/shop@ybl/250.00.png?tn=Order+42",
  "qr_svg_url": "https://your-host/qr/shop@ybl/250.00.svg?tn=Order+42"
}
```

Use `upi_uri` as the `href` of a Pay button on mobile, and `qr_svg_url` or `qr_png_url` as an `<img src>` for desktop users to scan.

---

## CORS

Cross-origin requests are allowed on `/api/*` and `/qr/*`. The HTML pages (`/`, `/{upi_id}`) do not send CORS headers.

Headers sent on API and QR responses:

```
Access-Control-Allow-Origin: *            (or the matching origin when restricted)
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Content-Type
Access-Control-Max-Age: 86400
```

By default every origin is allowed. To restrict it, set the `SENDUPI_CORS_ORIGINS` environment variable on the server to a comma-separated list, e.g. `https://app.example.com,http://localhost:3000`. Origins not in the list get no `Access-Control-Allow-Origin` header and the browser blocks the response.

Preflight `OPTIONS /api/link` returns `204 No Content` with the headers above.

---

## Conventions

- All API responses are JSON with `Content-Type: application/json`.
- Every API response includes a boolean `ok`. Successful responses have `"ok": true`; failures have `"ok": false` and an `error` string.
- Amounts are rupees as a JSON number with up to two decimals, e.g. `250.0` or `99.5`. In URLs they are always formatted with two decimals (`250.00`).
- Query parameters use the standard UPI short names (`pa`, `am`, `pn`, `tn`). Long aliases are accepted on `/api/link` for readability.
- Absolute URLs in responses are built from the host the request arrived on. Behind a reverse proxy, make sure it forwards the `Host` header (and `X-Forwarded-Proto` if you terminate TLS) so the URLs use your public hostname.

---

## Endpoints

### GET/POST `/api/link`

Builds a payment link, the UPI deep link, and QR image URLs for a UPI ID.

**Methods:** `GET` (query string), `POST` (JSON body or form-encoded body), `OPTIONS` (CORS preflight)

#### Parameters

| Parameter | Alias | Type | Required | Description |
| --- | --- | --- | --- | --- |
| `pa` | `upi_id` | string | yes | The payee's UPI ID / VPA, e.g. `shop@ybl`, `9876543210@paytm`. See [validation rules](#validation-rules). |
| `am` | `amount` | number or numeric string | no | Amount in rupees. Must be greater than `0` and at most `100000`. Rounded to two decimals. Omit to let the payer choose the amount in their app. |
| `pn` | `payee_name` | string | no | Payee name shown in the payer's UPI app. 1 to 50 characters; letters, digits, space, `.`, `_`, `-`. Defaults to the server's `SENDUPI_PAYEE_NAME` (`SendUPI`). |
| `tn` | `note` | string | no | Transaction note shown in the payer's UPI app and on the payment page. Same character rules as `pn`. |
| `inline` | | `png` or `svg` | no | Embed the QR image in the response body so you don't need a second request. See [inline](#inline-qr). |

When both a short name and its alias are sent, the short name wins.

A `pn` or `tn` that fails validation is silently dropped rather than rejected, so the link still builds; the response shows what was actually used (`payee_name`, `note`).

#### Response `200 OK`

| Field | Type | Description |
| --- | --- | --- |
| `ok` | `true` | |
| `upi_id` | string | The UPI ID as validated. |
| `amount` | number or `null` | Amount in rupees, or `null` if none was given. |
| `currency` | `"INR"` | Always INR. |
| `payee_name` | string | Name that will appear in the payer's app. |
| `note` | string or `null` | Transaction note, or `null` if none. |
| `upi_uri` | string | The `upi://pay?...` deep link. Opens the payer's UPI app on Android and iOS. Parameters are percent-encoded. |
| `page_url` | string | Absolute URL of the hosted SendUPI payment page for this link (QR, Pay Now, Download, Copy). |
| `qr_png_url` | string | Absolute URL of the QR as PNG with the rupee logo in the centre. |
| `qr_svg_url` | string | Absolute URL of the QR as SVG (no logo). Scales crisply at any size. |
| `qr_png_base64` | string | Only when `inline=png`. A `data:image/png;base64,...` URL usable directly in `<img src>`. |
| `qr_svg` | string | Only when `inline=svg`. The complete SVG markup. |

#### Examples

GET with all parameters:

```sh
curl "https://your-host/api/link?pa=shop@ybl&am=99.5&pn=Tea+Stall&tn=Table+4"
```

```json
{
  "ok": true,
  "upi_id": "shop@ybl",
  "amount": 99.5,
  "currency": "INR",
  "payee_name": "Tea Stall",
  "note": "Table 4",
  "upi_uri": "upi://pay?pa=shop%40ybl&pn=Tea+Stall&cu=INR&am=99.50&tn=Table+4",
  "page_url": "https://your-host/shop@ybl/99.50?pn=Tea+Stall&tn=Table+4",
  "qr_png_url": "https://your-host/qr/shop@ybl/99.50.png?pn=Tea+Stall&tn=Table+4",
  "qr_svg_url": "https://your-host/qr/shop@ybl/99.50.svg?pn=Tea+Stall&tn=Table+4"
}
```

GET with only a UPI ID (open amount):

```sh
curl "https://your-host/api/link?pa=shop@ybl"
```

```json
{
  "ok": true,
  "upi_id": "shop@ybl",
  "amount": null,
  "currency": "INR",
  "payee_name": "SendUPI",
  "note": null,
  "upi_uri": "upi://pay?pa=shop%40ybl&pn=SendUPI&cu=INR",
  "page_url": "https://your-host/shop@ybl",
  "qr_png_url": "https://your-host/qr/shop@ybl.png",
  "qr_svg_url": "https://your-host/qr/shop@ybl.svg"
}
```

POST with a JSON body using the long aliases:

```sh
curl -X POST https://your-host/api/link \
  -H "Content-Type: application/json" \
  -d '{"upi_id": "shop@ybl", "amount": 250, "note": "Order 42"}'
```

Response is identical in shape to the GET examples.

POST with a form body:

```sh
curl -X POST https://your-host/api/link -d "pa=shop@ybl&am=250"
```

#### Inline QR

Add `inline=png` to get the PNG embedded as a data URL:

```sh
curl "https://your-host/api/link?pa=shop@ybl&am=250&inline=png"
```

```json
{
  "ok": true,
  "upi_id": "shop@ybl",
  "amount": 250.0,
  "...": "...",
  "qr_png_base64": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAA..."
}
```

Add `inline=svg` to get the SVG markup:

```json
{
  "ok": true,
  "...": "...",
  "qr_svg": "<?xml version='1.0' encoding='UTF-8'?>\n<svg width=\"45mm\" height=\"45mm\" ...>...</svg>"
}
```

The inline PNG is roughly 6 KB of base64; the SVG markup is around 10 KB. Use the URL fields instead when you render many QR codes on one page, so the browser can cache them.

#### Error responses

| Status | `error` | When |
| --- | --- | --- |
| `400` | `Invalid or missing UPI ID (pa).` | `pa`/`upi_id` is missing or fails [validation](#validation-rules). |
| `400` | `Amount must be a number between 0.01 and 100000.` | `am`/`amount` was given but is not numeric, is zero or negative, or exceeds the limit. |
| `400` | `inline must be 'png' or 'svg'.` | `inline` has any other value. |
| `405` | `Method not allowed.` | Any method other than GET, POST, OPTIONS. |

```json
{ "ok": false, "error": "Invalid or missing UPI ID (pa)." }
```

---

### GET `/api/validate`

Checks whether a string is a well-formed UPI ID. This is a syntax check only; it does not confirm that the ID exists or belongs to anyone.

#### Parameters

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `pa` | string | yes | The UPI ID to check. Leading and trailing whitespace is trimmed. |

#### Response `200 OK`

| Field | Type | Description |
| --- | --- | --- |
| `ok` | `true` | Always true; the request itself succeeded. |
| `upi_id` | string | The trimmed input. |
| `valid` | boolean | Whether it matches the UPI ID format. |

```sh
curl "https://your-host/api/validate?pa=shop@ybl"
```

```json
{ "ok": true, "upi_id": "shop@ybl", "valid": true }
```

```sh
curl "https://your-host/api/validate?pa=not-a-vpa"
```

```json
{ "ok": true, "upi_id": "not-a-vpa", "valid": false }
```

A missing `pa` returns `"valid": false` with `"upi_id": ""`, not an error.

---

### GET `/qr/{upi_id}[/{amount}][.png|.svg]`

Returns the QR code image directly. Use this as an `<img src>` or download target.

#### Path segments

| Segment | Required | Description |
| --- | --- | --- |
| `upi_id` | yes | The payee's UPI ID. Must pass [validation](#validation-rules). |
| `amount` | no | Fixed amount in rupees. Invalid or out-of-range values are ignored and the QR is generated without an amount. |
| `.png` / `.svg` | no | Image format, appended to the last path segment. Defaults to PNG. |

#### Query parameters

| Parameter | Type | Required | Description |
| --- | --- | --- | --- |
| `pn` | string | no | Payee name encoded in the QR. Same rules as `/api/link`. |
| `tn` | string | no | Transaction note encoded in the QR. Same rules as `/api/link`. |

#### Response `200 OK`

| Format | `Content-Type` | Notes |
| --- | --- | --- |
| PNG | `image/png` | Error correction level H, 10 px per module, 2-module quiet zone, rupee logo centred. About 490×490 px for a typical link. |
| SVG | `image/svg+xml` | Same QR data, path-based, no logo. Sized `45mm` square by default; override with CSS or `width`/`height` attributes. |

Both carry `Cache-Control: public, max-age=86400` and the CORS headers listed above.

#### Examples

```
https://your-host/qr/shop@ybl                 PNG, open amount
https://your-host/qr/shop@ybl.svg             SVG, open amount
https://your-host/qr/shop@ybl/250             PNG, ₹250
https://your-host/qr/shop@ybl/250.00.png      PNG, ₹250 (as emitted by /api/link)
https://your-host/qr/shop@ybl/250.svg?tn=Order+42
```

```html
<img src="https://your-host/qr/shop@ybl/250.svg" width="240" height="240" alt="Scan to pay shop@ybl">
<a href="https://your-host/qr/shop@ybl/250.png" download="shop-250.png">Download QR</a>
```

#### Error responses

| Status | Body | When |
| --- | --- | --- |
| `404` | HTML page | `upi_id` fails validation. |

---

### GET `/healthz`

Liveness probe for load balancers and container health checks.

#### Response `200 OK`

```json
{ "status": "ok" }
```

---

## Errors

All `/api/*` errors use the same envelope:

```json
{ "ok": false, "error": "Human-readable message." }
```

| Status | Meaning |
| --- | --- |
| `400` | A parameter is missing or invalid. The `error` field says which. |
| `404` | Unknown `/api/...` path. |
| `405` | Method not supported on that path. |
| `500` | Unexpected server failure. |

The `/qr/*` routes return the HTML builder page (not JSON) on a 404, since they are image endpoints.

---

## Validation rules

**UPI ID (`pa`)** must match:

```
^[A-Za-z0-9][A-Za-z0-9._-]{1,254}@[A-Za-z][A-Za-z0-9]{1,63}$
```

In words: a handle of 2 to 255 characters (letters, digits, `.`, `_`, `-`, starting with a letter or digit), then `@`, then a PSP suffix of 2 to 64 letters or digits starting with a letter. Examples that pass: `shop@ybl`, `9876543210@paytm`, `first.last@okaxis`. Examples that fail: `x@ybl` (handle too short), `@ybl`, `shop@`, `shop @ybl`, `shop@1bank`.

**Amount (`am`)** must parse as a decimal number, be greater than `0`, and be at most `100000` (the usual per-transaction UPI ceiling). It is rounded to two decimals. `1e2` is accepted as `100.0`.

**Payee name (`pn`) and note (`tn`)** must be 1 to 50 characters from: letters, digits, space, `.`, `_`, `-`. Anything else causes the value to be dropped (not rejected). This keeps the UPI URI safe to embed in HTML and QR codes.

---

## Client examples

### JavaScript (fetch)

```js
async function buildUpiLink({ upiId, amount, note, payeeName }) {
  const params = new URLSearchParams({ pa: upiId });
  if (amount) params.set("am", String(amount));
  if (note) params.set("tn", note);
  if (payeeName) params.set("pn", payeeName);

  const res = await fetch(`https://your-host/api/link?${params}`);
  const data = await res.json();
  if (!data.ok) throw new Error(data.error);
  return data;
}
```

### React

```jsx
import { useEffect, useState } from "react";

const API = "https://your-host";

export function UpiPay({ upiId, amount, note }) {
  const [link, setLink] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    const params = new URLSearchParams({ pa: upiId });
    if (amount) params.set("am", amount);
    if (note) params.set("tn", note);
    fetch(`${API}/api/link?${params}`)
      .then((r) => r.json())
      .then((d) => (d.ok ? setLink(d) : setError(d.error)))
      .catch((e) => setError(e.message));
  }, [upiId, amount, note]);

  if (error) return <p>{error}</p>;
  if (!link) return <p>Loading…</p>;
  return (
    <div>
      <img src={link.qr_svg_url} width={240} height={240} alt={`Pay ${link.upi_id}`} />
      <a href={link.upi_uri}>Pay {link.amount ? `₹${link.amount}` : "now"}</a>
    </div>
  );
}
```

`upi://` links only open on a phone with a UPI app installed. On desktop, show the QR and let the user scan it.

### Python (requests)

```python
import requests

r = requests.post(
    "https://your-host/api/link",
    json={"upi_id": "shop@ybl", "amount": 250, "note": "Order 42"},
    timeout=10,
)
data = r.json()
if not data["ok"]:
    raise RuntimeError(data["error"])
print(data["upi_uri"])
```

### Node (axios)

```js
const { data } = await axios.get("https://your-host/api/link", {
  params: { pa: "shop@ybl", am: 250, inline: "png" },
});
if (!data.ok) throw new Error(data.error);
// data.qr_png_base64 can be used as <img src> directly
```

---

## Configuration

Server-side environment variables that affect the API:

| Variable | Default | Effect |
| --- | --- | --- |
| `SENDUPI_PAYEE_NAME` | `SendUPI` | Default `pn` when the request doesn't supply one. |
| `SENDUPI_CORS_ORIGINS` | `*` | Comma-separated list of origins allowed on `/api/*` and `/qr/*`. |
| `PORT` | `5000` | Listening port (used by `start.sh` and the Dockerfile). |

There is no rate limiting built in. If you expose the API publicly, put it behind a reverse proxy or CDN that can rate-limit `/api/` and `/qr/`.
