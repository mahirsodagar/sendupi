#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""UPAYI: turn any UPI ID into a shareable payment link and QR code."""

import io
import os
import re
from urllib.parse import urlencode

import qrcode
from flask import Flask, abort, render_template, request, send_file
from qrcode.image.styledpil import StyledPilImage

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOGO_PATH = os.path.join(BASE_DIR, "logo.jpg")

DEFAULT_PAYEE_NAME = os.environ.get("UPAYI_PAYEE_NAME", "UPAYI")
MAX_AMOUNT = 100000.0  # NPCI per-transaction ceiling for most UPI apps.

# NPCI VPA format: handle@psp, e.g. name@okaxis or 9876543210@ybl.
UPI_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,254}@[A-Za-z][A-Za-z0-9]{1,63}$")
# Free text passed to the UPI app; keep it to plain printable characters.
TEXT_RE = re.compile(r"^[A-Za-z0-9 ._-]{1,50}$")

app = Flask(__name__, template_folder="views", static_folder="static")
app.secret_key = os.environ.get("SECRET", os.urandom(24))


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


def create_qr(upi_uri):
    """Render the UPI URI as a PNG with the logo embedded, fully in memory."""
    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=2,
    )
    qr.add_data(upi_uri)
    qr.make(fit=True)
    img = qr.make_image(
        image_factory=StyledPilImage,
        embeded_image_path=LOGO_PATH if os.path.exists(LOGO_PATH) else None,
    )
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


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
    if not is_valid_upi_id(upi_id):
        abort(404)
    upi_uri = build_upi_uri(
        upi_id,
        parse_amount(amount),
        clean_text(request.args.get("pn")),
        clean_text(request.args.get("tn")),
    )
    response = send_file(create_qr(upi_uri), mimetype="image/png")
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@app.route("/")
def homepage():
    return render_template("create.html")


@app.route("/<upi_id>")
@app.route("/<upi_id>/<amount>")
def payment(upi_id, amount=None):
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
    return render_template("create.html", error="Page not found."), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
