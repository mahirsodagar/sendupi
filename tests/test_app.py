import os
import sys
from urllib.parse import parse_qs, urlparse

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main  # noqa: E402


@pytest.fixture
def client():
    main.app.config["TESTING"] = True
    with main.app.test_client() as c:
        yield c


# --- pure helpers -----------------------------------------------------------

@pytest.mark.parametrize("vpa", ["sumanjay@ibl", "9876543210@ybl", "a.b-c_d@okaxis", "addfi.55550126200441@fbl"])
def test_valid_upi_ids(vpa):
    assert main.is_valid_upi_id(vpa)


@pytest.mark.parametrize("vpa", ["", "nohandle", "@ybl", "x@", "a@1bank", "a b@ybl", 'x"onclick=alert(1)@ybl', "a@b"])
def test_invalid_upi_ids(vpa):
    assert not main.is_valid_upi_id(vpa)


@pytest.mark.parametrize("raw,expected", [
    ("100", 100.0), ("99.999", 100.0), ("0.5", 0.5), ("1e2", 100.0),
    (None, None), ("", None), ("None", None), ("abc", None), ("0", None), ("-5", None), ("1000000", None),
])
def test_parse_amount(raw, expected):
    assert main.parse_amount(raw) == expected


def test_build_upi_uri_encodes_params():
    uri = main.build_upi_uri("shop@ybl", 12.5, "My Shop", "Order 42")
    parsed = urlparse(uri)
    assert parsed.scheme == "upi" and parsed.netloc == "pay"
    q = parse_qs(parsed.query)
    assert q == {"pa": ["shop@ybl"], "pn": ["My Shop"], "cu": ["INR"], "am": ["12.50"], "tn": ["Order 42"]}


def test_build_upi_uri_without_amount():
    q = parse_qs(urlparse(main.build_upi_uri("shop@ybl")).query)
    assert "am" not in q and "tn" not in q and q["pn"] == [main.DEFAULT_PAYEE_NAME]


def test_create_qr_returns_png():
    buf = main.create_qr("upi://pay?pa=shop@ybl")
    assert buf.read(8) == b"\x89PNG\r\n\x1a\n"


# --- routes -----------------------------------------------------------------

def test_homepage(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"Create shareable UPI Payment links" in r.data


def test_payment_page_without_amount(client):
    r = client.get("/sumanjay@ibl")
    assert r.status_code == 200
    assert b"Paying to" in r.data
    assert b'href="upi://pay?pa=sumanjay%40ibl&amp;pn=UPAYI&amp;cu=INR"' in r.data
    assert b'src="/qr/sumanjay@ibl"' in r.data


def test_payment_page_with_amount_and_note(client):
    r = client.get("/sumanjay@ibl/250?tn=Chai&pn=Tea%20Stall")
    assert r.status_code == 200
    assert "Paying ₹250.00".encode() in r.data
    assert b"am=250.00" in r.data and b"tn=Chai" in r.data and b"pn=Tea+Stall" in r.data
    assert b"/qr/sumanjay@ibl/250.00?" in r.data


def test_payment_page_ignores_bad_amount(client):
    r = client.get("/sumanjay@ibl/abc")
    assert r.status_code == 200
    assert b"Paying to" in r.data and b"am=" not in r.data


def test_invalid_upi_id_is_rejected_and_escaped(client):
    r = client.get('/x"><img onerror=alert(1)>@ybl')
    assert r.status_code == 400
    assert b"<img onerror" not in r.data
    assert b"valid UPI ID" in r.data


def test_non_upi_path_shows_builder(client):
    r = client.get("/anything")
    assert r.status_code == 200
    assert b"Create shareable UPI Payment links" in r.data


def test_qr_route(client):
    r = client.get("/qr/sumanjay@ibl/10")
    assert r.status_code == 200
    assert r.mimetype == "image/png"
    assert r.data[:8] == b"\x89PNG\r\n\x1a\n"
    assert "max-age" in r.headers["Cache-Control"]


def test_qr_route_rejects_invalid_id(client):
    assert client.get("/qr/not-a-vpa").status_code == 404


def test_static_css_served(client):
    r = client.get("/static/css/style.css")
    assert r.status_code == 200 and r.mimetype == "text/css"


def test_healthz(client):
    assert client.get("/healthz").get_json() == {"status": "ok"}


# --- JSON API ---------------------------------------------------------------

def test_api_link_get(client):
    r = client.get("/api/link?pa=sumanjay@ibl&am=250&tn=Chai&pn=Tea%20Stall")
    assert r.status_code == 200
    d = r.get_json()
    assert d["ok"] and d["upi_id"] == "sumanjay@ibl" and d["amount"] == 250.0
    assert d["payee_name"] == "Tea Stall" and d["note"] == "Chai"
    assert d["upi_uri"] == "upi://pay?pa=sumanjay%40ibl&pn=Tea+Stall&cu=INR&am=250.00&tn=Chai"
    assert d["page_url"].endswith("/sumanjay@ibl/250.00?pn=Tea+Stall&tn=Chai")
    assert d["qr_png_url"].endswith("/qr/sumanjay@ibl/250.00.png?pn=Tea+Stall&tn=Chai")
    assert d["qr_svg_url"].endswith("/qr/sumanjay@ibl/250.00.svg?pn=Tea+Stall&tn=Chai")
    assert "qr_png_base64" not in d


def test_api_link_post_json_with_inline_png(client):
    r = client.post("/api/link", json={"upi_id": "shop@ybl", "amount": 10, "inline": "png"})
    d = r.get_json()
    assert r.status_code == 200 and d["ok"]
    assert d["qr_png_base64"].startswith("data:image/png;base64,")
    assert d["page_url"].endswith("/shop@ybl/10.00")


def test_api_link_inline_svg(client):
    d = client.get("/api/link?pa=shop@ybl&inline=svg").get_json()
    assert d["qr_svg"].lstrip().startswith("<?xml") or "<svg" in d["qr_svg"]
    assert d["amount"] is None and d["page_url"].endswith("/shop@ybl")


@pytest.mark.parametrize("qs,msg", [
    ("", "UPI ID"), ("pa=bad", "UPI ID"), ("pa=shop@ybl&am=abc", "Amount"),
    ("pa=shop@ybl&am=0", "Amount"), ("pa=shop@ybl&inline=gif", "inline"),
])
def test_api_link_errors(client, qs, msg):
    r = client.get("/api/link?" + qs)
    assert r.status_code == 400
    d = r.get_json()
    assert d["ok"] is False and msg in d["error"]


def test_api_cors_headers(client):
    r = client.options("/api/link", headers={"Origin": "http://localhost:3000"})
    assert r.status_code == 204
    assert r.headers["Access-Control-Allow-Origin"] == "*"
    r = client.get("/qr/shop@ybl")
    assert r.headers["Access-Control-Allow-Origin"] == "*"
    r = client.get("/")
    assert "Access-Control-Allow-Origin" not in r.headers


def test_api_validate(client):
    assert client.get("/api/validate?pa=shop@ybl").get_json()["valid"] is True
    assert client.get("/api/validate?pa=nope").get_json()["valid"] is False


def test_api_404_is_json(client):
    r = client.get("/api/nothing")
    assert r.status_code == 404 and r.get_json()["ok"] is False


def test_qr_svg_and_png_suffixes(client):
    r = client.get("/qr/shop@ybl/10.svg")
    assert r.status_code == 200 and r.mimetype == "image/svg+xml" and b"<svg" in r.data
    r = client.get("/qr/shop@ybl.svg")
    assert r.status_code == 200 and r.mimetype == "image/svg+xml"
    r = client.get("/qr/shop@ybl/10.png")
    assert r.status_code == 200 and r.mimetype == "image/png"
