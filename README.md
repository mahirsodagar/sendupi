# [upayi.ml](https://upayi.ml/)

---

### Show some :heart: and :star: the repo to support the project

[![GitHub stars](https://img.shields.io/github/stars/cyberboysumanjay/upayi.svg?style=social&label=Star)](https://github.com/cyberboysumanjay/upayi) ![GitHub followers](https://img.shields.io/github/followers/cyberboysumanjay.svg?style=social&label=Follow)

[![Telegram Channel](https://img.shields.io/badge/Telegram-Channel-orange)](https://telegram.dog/sjprojects) [![made-with-flask](https://img.shields.io/badge/Made%20with-Flask-1f425f.svg)](https://flask.palletsprojects.com/) ![Hits](https://hits.seeyoufarm.com/api/count/incr/badge.svg?url=https://github.com/cyberboysumanjay/upayi)

---

## Running it yourself

```sh
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py                # dev server on http://localhost:5000
./start.sh                    # production (gunicorn, honours $PORT)
```

Or with Docker:

```sh
docker build -t upayi . && docker run -p 5000:5000 upayi
```

Run the tests with `pip install -r requirements-dev.txt && pytest`.

### Link format

| URL | Result |
| --- | --- |
| `/<upi-id>` | Payment page and QR, payer chooses the amount |
| `/<upi-id>/<amount>` | Fixed amount (rupees, up to two decimals) |
| `/<upi-id>/<amount>?tn=Order+42` | Adds a transaction note shown in the UPI app |
| `/<upi-id>?pn=My+Shop` | Overrides the payee name shown in the UPI app |
| `/qr/<upi-id>/<amount>` | The bare QR as a PNG (same `tn`/`pn` options) |

Set `UPAYI_PAYEE_NAME` to change the default payee name (`UPAYI`). Nothing is stored server-side; QR codes are generated in memory per request.

### JSON API

Full reference with every parameter and response field: **[API.md](API.md)**.

Use the API from your own frontend instead of the built-in pages. CORS is enabled on `/api/*` and `/qr/*` for every origin by default; set `UPAYI_CORS_ORIGINS=https://app.example.com,http://localhost:3000` to restrict it.

**`GET /api/link`** or **`POST /api/link`** (JSON or form body)

| Param | Alias | Required | Meaning |
| --- | --- | --- | --- |
| `pa` | `upi_id` | yes | UPI ID / VPA, e.g. `shop@ybl` |
| `am` | `amount` | no | Amount in rupees, `0.01` to `100000` |
| `pn` | `payee_name` | no | Payee name shown in the UPI app (max 50 chars) |
| `tn` | `note` | no | Transaction note (max 50 chars) |
| `inline` | | no | `png` adds `qr_png_base64` (data URL); `svg` adds `qr_svg` (markup) |

```sh
curl "https://your-host/api/link?pa=shop@ybl&am=250&tn=Order+42"
```

```json
{
  "ok": true,
  "upi_id": "shop@ybl",
  "amount": 250.0,
  "currency": "INR",
  "payee_name": "UPAYI",
  "note": "Order 42",
  "upi_uri": "upi://pay?pa=shop%40ybl&pn=UPAYI&cu=INR&am=250.00&tn=Order+42",
  "page_url": "https://your-host/shop@ybl/250.00?tn=Order+42",
  "qr_png_url": "https://your-host/qr/shop@ybl/250.00.png?tn=Order+42",
  "qr_svg_url": "https://your-host/qr/shop@ybl/250.00.svg?tn=Order+42"
}
```

Errors come back as `{"ok": false, "error": "..."}` with a 400 status.

Other endpoints:

- `GET /api/validate?pa=<upi-id>` → `{"ok": true, "valid": true|false}`
- `GET /qr/<upi-id>[/<amount>].png` → PNG with logo (default when no suffix)
- `GET /qr/<upi-id>[/<amount>].svg` → plain SVG, scales crisply at any size
- `GET /healthz`

**React example**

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

The `upi://` link only opens on a phone with a UPI app installed; on desktop, show the QR instead.

---

<div align="center">
  <img src="static/img/hero.png" width="180" />
  <h2><b>Features</b></h2>
  <p style="font-size:20px">
  100% Free :heart_eyes:<br>
  100% Secure :lock:<br>
  Scan and Pay Support :mag_right:<br>
  No Hidden Charges :no_entry_sign:<br>
  Set Fixed Amount :dollar:<br>
  No Data Storage :tada:<br>
  Simple Interface :boom:<br>
  Supports all UPI Apps :heavy_check_mark:<br>

  <br>
  (Some of them are shown :point_down: )
<img src="https://telegra.ph/file/7d64009e34ffb8c246b87.png" alt="Some UPI Apps">

  <h4>Secure :lock: and Instant :zap: Payments Powered :muscle: By</h4>
  <br>

  <img src="https://telegra.ph/file/03c4581ebd2a0e21972de.png">
  <br><br>
  <img src="https://telegra.ph/file/e290ab4d1dbf1ae1dab10.png">

---

<img src="https://telegra.ph/file/7810d7fa8f7d31a55164f.png" alt="Digital-India">

---

<h2><b>Donate</b></h2>
<p style="font-size:20px">
If you wish you can donate to me using my <a href="https://upayi.ml/sumanjay@ibl">UPI Link</a> :wink:<br>
You can use the above link and donate any amount you wish to test this service :stuck_out_tongue:
</p>

---

<h2><b>Note</b></h2>
<p style="font-size:20px">
<b>This service is completely free to use.</b><br>
Donating doesn't unlock any feature and it's completely optional.<br>It'll help me in covering domain charges<br>(Currently I got it from GitHub Student Pack :stuck_out_tongue_winking_eye:)<br><br>
Forking this project and <b>changing author name won't make you developer</b>
</p>

---

## [![Deploy](https://button.deta.dev/1/svg)](https://go.deta.dev/deploy?repo=https://github.com/cyberboysumanjay/upayi)

<h4><a href="https://upayi.ml/">Click here to create your UPI link</a></h4>
<h3>Made with :heart: by <a href="https://cyberboysumanjay.github.io" alt="Sumanjay">Sumanjay</a>
</div>

---
