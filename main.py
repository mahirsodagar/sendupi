#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SendUPI: turn any UPI ID into a shareable payment link and QR code."""

import base64
import io
import os
import re
from urllib.parse import urlencode

import qrcode
from flask import Flask, abort, jsonify, render_template, request, send_file
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.svg import SvgPathImage

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOGO_PATH = os.path.join(BASE_DIR, "logo.jpg")

DEFAULT_PAYEE_NAME = os.environ.get("SENDUPI_PAYEE_NAME", "SendUPI")
MAX_AMOUNT = 100000.0  # NPCI per-transaction ceiling for most UPI apps.

# NPCI VPA format: handle@psp, e.g. name@okaxis or 9876543210@ybl.
UPI_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,254}@[A-Za-z][A-Za-z0-9]{1,63}$")
# Free text passed to the UPI app; keep it to plain printable characters.
TEXT_RE = re.compile(r"^[A-Za-z0-9 ._-]{1,50}$")

# Comma-separated list of allowed origins for /api and /qr, or "*" (default).
CORS_ORIGINS = [o.strip() for o in os.environ.get("SENDUPI_CORS_ORIGINS", "*").split(",") if o.strip()]

app = Flask(__name__, template_folder="views", static_folder="static")
app.secret_key = os.environ.get("SECRET", os.urandom(24))


@app.after_request
def add_cors_headers(response):
    if request.path.startswith(("/api/", "/qr/")):
        origin = request.headers.get("Origin")
        if "*" in CORS_ORIGINS:
            response.headers["Access-Control-Allow-Origin"] = "*"
        elif origin in CORS_ORIGINS:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Max-Age"] = "86400"
    return response


def is_valid_upi_id(upi_id):
    return bool(upi_id) and UPI_ID_RE.match(upi_id) is not None


def parse_amount(raw):
    """Return the amount rounded to paise, or None if absent/invalid."""
    if raw in (None, "", "None"):
        return None
    try:
        amount = round(float(raw), 2)
    except (TypeError, ValueError):
        return None
    if amount <= 0 or amount > MAX_AMOUNT:
        return None
    return amount


def clean_text(raw, default=None):
    if raw and TEXT_RE.match(raw):
        return raw.strip()
    return default


def format_amount(amount):
    return f"{amount:,.2f}"


def build_upi_uri(upi_id, amount=None, payee_name=None, note=None):
    params = {
        "pa": upi_id,
        "pn": payee_name or DEFAULT_PAYEE_NAME,
        "cu": "INR",
    }
    if amount:
        params["am"] = f"{amount:.2f}"
    if note:
        params["tn"] = note
    return "upi://pay?" + urlencode(params)


def _make_qr(upi_uri):
    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=2,
    )
    qr.add_data(upi_uri)
    qr.make(fit=True)
    return qr


def create_qr(upi_uri):
    """Render the UPI URI as a PNG with the logo embedded, fully in memory."""
    img = _make_qr(upi_uri).make_image(
        image_factory=StyledPilImage,
        embeded_image_path=LOGO_PATH if os.path.exists(LOGO_PATH) else None,
    )
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def create_qr_svg(upi_uri):
    """Render the UPI URI as a plain SVG (no logo), fully in memory."""
    img = _make_qr(upi_uri).make_image(image_factory=SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    buf.seek(0)
    return buf


def qr_options():
    return {"pn": clean_text(request.args.get("pn")), "tn": clean_text(request.args.get("tn"))}


def qr_response(upi_id, amount, fmt, pn=None, tn=None):
    upi_uri = build_upi_uri(upi_id, amount, pn, tn)
    if fmt == "svg":
        response = send_file(create_qr_svg(upi_uri), mimetype="image/svg+xml")
    else:
        response = send_file(create_qr(upi_uri), mimetype="image/png")
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


def payment_context(upi_id, raw_amount):
    amount = parse_amount(raw_amount)
    payee_name = clean_text(request.args.get("pn"))
    note = clean_text(request.args.get("tn"))
    upi_uri = build_upi_uri(upi_id, amount, payee_name, note)
    qr_query = {k: v for k, v in request.args.items() if k in ("pn", "tn") and clean_text(v)}
    qr_path = f"/qr/{upi_id}" + (f"/{amount:.2f}" if amount else "")
    if qr_query:
        qr_path += "?" + urlencode(qr_query)
    return {
        "id": upi_id,
        "amount": amount,
        "amount_display": format_amount(amount) if amount else None,
        "payee_name": payee_name,
        "note": note,
        "upi_uri": upi_uri,
        "qr_url": qr_path,
        "download_name": f"{upi_id}{'_' + format(amount, '.2f') if amount else ''}_qr.png",
    }


@app.route("/qr/<upi_id>")
@app.route("/qr/<upi_id>/<amount>")
def serve_qr(upi_id, amount=None):
    # Accept an optional .svg / .png suffix on the last path segment.
    fmt = "png"
    last = amount if amount is not None else upi_id
    if last.lower().endswith((".svg", ".png")):
        fmt, last = last[-3:].lower(), last[:-4]
        if amount is not None:
            amount = last
        else:
            upi_id = last
    if not is_valid_upi_id(upi_id):
        abort(404)
    return qr_response(upi_id, parse_amount(amount), fmt, **qr_options())


# --- JSON API ---------------------------------------------------------------

def api_error(message, status=400):
    return jsonify({"ok": False, "error": message}), status


def api_payload(upi_id, amount, pn, tn, inline=None):
    opts = {k: v for k, v in (("pn", pn), ("tn", tn)) if v}
    qs = ("?" + urlencode(opts)) if opts else ""
    amount_seg = f"/{amount:.2f}" if amount else ""
    base = request.url_root.rstrip("/")
    upi_uri = build_upi_uri(upi_id, amount, pn, tn)
    data = {
        "ok": True,
        "upi_id": upi_id,
        "amount": amount,
        "currency": "INR",
        "payee_name": pn or DEFAULT_PAYEE_NAME,
        "note": tn,
        "upi_uri": upi_uri,
        "page_url": f"{base}/{upi_id}{amount_seg}{qs}",
        "qr_png_url": f"{base}/qr/{upi_id}{amount_seg}.png{qs}",
        "qr_svg_url": f"{base}/qr/{upi_id}{amount_seg}.svg{qs}",
    }
    if inline == "png":
        data["qr_png_base64"] = "data:image/png;base64," + base64.b64encode(create_qr(upi_uri).read()).decode()
    elif inline == "svg":
        data["qr_svg"] = create_qr_svg(upi_uri).read().decode()
    return data


@app.route("/api/link", methods=["GET", "POST", "OPTIONS"])
def api_link():
    """Build a payment link from pa (UPI ID), am (amount), pn (payee name), tn (note).

    GET uses the query string; POST accepts the same keys as JSON or form data.
    Add inline=png or inline=svg to embed the QR in the response body.
    """
    if request.method == "OPTIONS":
        return "", 204
    src = request.get_json(silent=True) or request.form if request.method == "POST" else request.args
    src = src or {}
    upi_id = (src.get("pa") or src.get("upi_id") or "").strip()
    if not is_valid_upi_id(upi_id):
        return api_error("Invalid or missing UPI ID (pa).")
    raw_amount = src.get("am", src.get("amount"))
    amount = parse_amount(raw_amount if raw_amount is None else str(raw_amount))
    if raw_amount not in (None, "") and amount is None:
        return api_error(f"Amount must be a number between 0.01 and {MAX_AMOUNT:.0f}.")
    pn = clean_text(src.get("pn") or src.get("payee_name"))
    tn = clean_text(src.get("tn") or src.get("note"))
    inline = (src.get("inline") or "").lower() or None
    if inline not in (None, "png", "svg"):
        return api_error("inline must be 'png' or 'svg'.")
    return jsonify(api_payload(upi_id, amount, pn, tn, inline))


@app.route("/api/validate")
def api_validate():
    upi_id = (request.args.get("pa") or "").strip()
    return jsonify({"ok": True, "upi_id": upi_id, "valid": is_valid_upi_id(upi_id)})


@app.errorhandler(405)
def method_not_allowed(_):
    if request.path.startswith("/api/"):
        return api_error("Method not allowed.", 405)
    return render_template("create.html", error="Method not allowed."), 405


@app.route("/")
def homepage():
    return render_template("create.html")


@app.route("/<upi_id>")
@app.route("/<upi_id>/<amount>")
def payment(upi_id, amount=None):
    if upi_id == "api":
        abort(404)
    if "@" not in upi_id:
        # Not a UPI ID: show the link builder.
        return render_template("create.html")
    if not is_valid_upi_id(upi_id):
        return render_template("create.html", error="That doesn't look like a valid UPI ID."), 400
    return render_template("home.html", **payment_context(upi_id, amount))


@app.route("/healthz")
def healthz():
    return {"status": "ok"}


@app.errorhandler(404)
def not_found(_):
    if request.path.startswith("/api/"):
        return api_error("Not found.", 404)
    return render_template("create.html", error="Page not found."), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
