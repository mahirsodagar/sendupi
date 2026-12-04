# SendUPI

Turn any UPI ID into a shareable payment link and QR code. Free, no sign-up, nothing stored.

- `https://your-host/<upi-id>` → payment page with QR and a Pay Now button
- `https://your-host/<upi-id>/<amount>` → same, with a fixed amount
- JSON API for using it from your own app: see **[API.md](API.md)**

## Running it yourself

```sh
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py                # dev server on http://localhost:5000
./start.sh                    # production (gunicorn, honours $PORT)
```

Or with Docker:

```sh
docker build -t sendupi . && docker run -p 5000:5000 sendupi
```

Run the tests with `pip install -r requirements-dev.txt && pytest`.

Deploys to Vercel as-is using the included `vercel.json`.

## Link format

| URL                              | Result                                        |
| -------------------------------- | --------------------------------------------- |
| `/<upi-id>`                      | Payment page and QR, payer chooses the amount |
| `/<upi-id>/<amount>`             | Fixed amount (rupees, up to two decimals)     |
| `/<upi-id>/<amount>?tn=Order+42` | Adds a transaction note shown in the UPI app  |
| `/<upi-id>?pn=My+Shop`           | Overrides the payee name shown in the UPI app |
| `/qr/<upi-id>/<amount>.png`      | The bare QR as PNG (same `tn`/`pn` options)   |
| `/qr/<upi-id>/<amount>.svg`      | The bare QR as SVG                            |

## Configuration

| Variable               | Default   | Effect                                                         |
| ---------------------- | --------- | -------------------------------------------------------------- |
| `SENDUPI_PAYEE_NAME`   | `SendUPI` | Default payee name shown in the payer's UPI app                |
| `SENDUPI_CORS_ORIGINS` | `*`       | Comma-separated origins allowed to call `/api/*` and `/qr/*`   |
| `PORT`                 | `5000`    | Listening port for `start.sh` and the Dockerfile               |

Nothing is stored server-side; QR codes are generated in memory per request.

## JSON API

Full reference with every parameter and response field: **[API.md](API.md)**.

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

## License

GPL-3.0. See [LICENSE](LICENSE).

SendUPI started as a fork of [upayi](https://github.com/cyberboysumanjay/upayi) by Sumanjay and has since been rewritten; the original is also GPL-3.0.
