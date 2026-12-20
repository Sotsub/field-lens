"""Offline review notebook. Start with python -m field_lens.notebook."""

import argparse
import base64
import csv
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO, StringIO
import json
from math import isfinite
from pathlib import Path
import secrets
import sqlite3
from urllib.parse import parse_qs, urlsplit

from .baseline import load_manifest
from .evaluation import evaluate, fit, outline
from .photo_experiment import PRIVATE, assign_folds, extract
from .photo_pilot import ADDITIONAL_IDS, SAMPLE_IDS
from .photo_readiness import EXPLORATION_IDS, read_inventory
from .silhouettes import LABELS, measure
from .specimens import render


WEB = Path(__file__).with_name("web")
LIMIT = 6 * 1024 * 1024
COLUMNS = ("id", "source", "lighting", "mode", "prediction", "reason", "distance",
           "correction", "overlap")


def png(image):
    out = BytesIO()
    image.save(out, format="PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def decode(data):
    from PIL import Image, ImageOps

    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG")) as im:
            if im.width * im.height > 16_000_000 or getattr(im, "n_frames", 1) != 1:
                raise ValueError("Use a single image up to 16 megapixels.")
            im.thumbnail((1200, 1200))
            return copy_pixels(ImageOps.exif_transpose(im).convert("RGB"))
    except (OSError, SyntaxError, Image.DecompressionBombError, OverflowError) as exc:
        raise ValueError("Cannot read this image. Try a JPEG or PNG.") from exc


def photo_references():
    """Optional local provisional references, kept separate from the illustrated demo."""
    with (PRIVATE / "photo_inventory.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = read_inventory(f)
    with (PRIVATE / "exploration_review.csv").open(encoding="utf-8-sig", newline="") as f:
        folds = assign_folds(rows, list(csv.DictReader(f)), SAMPLE_IDS + ADDITIONAL_IDS)
    if set(folds) != set(EXPLORATION_IDS):
        raise ValueError("unexpected reference cohort")
    training, validation, previews = {}, [], {}
    for row in rows:
        key = row["sample_id"]
        if key not in folds:
            continue
        example, photo, _ = extract(row, folds[key])
        if example.measurement.reason:
            continue
        pair = example.label, example.measurement
        if example.fold == 4:
            validation.append(pair)
        else:
            training[key] = pair
            previews[key] = png(copy_pixels(photo))
    return fit(training, validation, True), previews


def copy_pixels(photo):
    """Copy only decoded RGB pixels into the local preview."""
    from PIL import Image

    return Image.frombytes("RGB", photo.size, photo.tobytes())


class Notebook:
    def __init__(self, db, photos=False):
        self.db = db
        self.db.execute("""CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY, source TEXT, lighting TEXT, mode TEXT, prediction TEXT,
            reason TEXT, distance REAL, correction TEXT, overlap TEXT, fingerprint TEXT)""")
        self.pending = {}
        self.model, self.cases, self.scores = evaluate()
        self.samples = {s.sample_id: s for s in load_manifest()}
        self.private = photo_references() if photos else None

    def illustration(self, key):
        sample = self.samples[key]
        return render(sample.plant_id, sample.lighting)[0]

    def analyze(self, key, data, point):
        from PIL import Image

        upload = key == "upload"
        if upload:
            if not data or len(data) > LIMIT:
                raise ValueError("Choose a JPEG or PNG up to 6 MiB.")
            photo = decode(data)
        elif key in {case["id"] for case in self.cases} and not data:
            photo = self.illustration(key)
        else:
            raise ValueError("Unknown specimen.")
        mask = outline(photo, point)
        height, width = len(mask), len(mask[0])
        values = measure(mask)
        model = self.private[0] if upload and self.private else self.model
        prediction = model.model.predict(values, model.cutoff)
        closest = model.closest(values)
        reference = None
        if closest:
            thumb = (self.private[1][closest] if upload and self.private
                     else png(self.illustration(closest)))
            reference = dict(id=closest, label=model.references[closest][0], image=thumb)
        reason = prediction.reason
        if upload and not reason:
            reason = "provisional_reference" if self.private else "illustrated_reference"
        label = "review" if reason else prediction.label
        token = secrets.token_hex(16)
        if len(self.pending) >= 64:
            self.pending.pop(next(iter(self.pending)))
        self.pending[token] = (key, "point" if point else "centre", label, reason or "",
                               prediction.distance, sha256(data).hexdigest() if upload else key)
        binary = Image.frombytes("L", (width, height), bytes(255 * v for line in mask for v in line))
        return dict(token=token, image=png(photo), mask=png(binary), width=width, height=height,
                    pixels=sum(map(sum, mask)), point=point, features=values.values,
                    label=label, reason=reason, nearest=reference, distance=prediction.distance,
                    cutoff=model.cutoff if isfinite(model.cutoff) else None,
                    private=bool(upload and self.private))

    def save(self, form):
        if not isinstance(form, dict):
            raise ValueError("Choose a review label.")
        token, correction, lighting, overlap = (form.get(k) for k in
                                                ("token", "correction", "lighting", "overlap"))
        if not isinstance(token, str) or token not in self.pending:
            raise ValueError("Run the analysis again before saving.")
        source, mode, prediction, reason, distance, fingerprint = self.pending[token]
        if (correction not in (*LABELS, "unfamiliar", "uncertain")
                or lighting not in ("unknown", "sun", "shade") or type(overlap) is not bool):
            raise ValueError("Invalid review values.")
        if source != "upload":
            lighting = self.samples[source].lighting
        with self.db:
            self.db.execute("INSERT INTO reviews VALUES(NULL,?,?,?,?,?,?,?,?,?)",
                            (source, lighting, mode, prediction, reason, distance, correction,
                             "yes" if overlap else "no", fingerprint))
        del self.pending[token]

    def history(self):
        columns = ", ".join(COLUMNS)
        return [dict(zip(COLUMNS, row)) for row in
                self.db.execute(f"SELECT {columns} FROM reviews ORDER BY id DESC")]

    def export(self):
        stream = StringIO(newline="")
        writer = csv.DictWriter(stream, COLUMNS)
        writer.writeheader()
        writer.writerows(self.history())
        return stream.getvalue().encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # No image identifiers, request paths or payloads in access logs.

    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def send(self, status, payload, kind="application/json"):
        if kind == "application/json":
            payload = json.dumps(payload, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        if kind == "text/csv":
            self.send_header("Content-Disposition", 'attachment; filename="fieldlens-reviews.csv"')
        self.end_headers()
        self.wfile.write(payload)

    def allowed(self):
        host = f"127.0.0.1:{self.server.server_port}"
        return self.headers.get("Host") == host and self.headers.get("Origin", "http://" + host) == "http://" + host

    def do_GET(self):
        if not self.allowed():
            return self.send(403, {"error": "Local requests only."})
        app = self.server.notebook
        static = {"/": ("index.html", "text/html; charset=utf-8"),
                  "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
        if self.path in static:
            name, kind = static[self.path]
            return self.send(200, (WEB / name).read_bytes(), kind)
        if self.path == "/state":
            return self.send(200, dict(cases=app.cases, scores=app.scores, reviews=app.history()))
        if self.path == "/reviews.csv":
            return self.send(200, app.export(), "text/csv")
        if self.path.startswith("/demo/") and self.path[6:] in {c["id"] for c in app.cases}:
            return self.send(200, {"image": png(app.illustration(self.path[6:]))})
        self.send(404, {"error": "Unknown page."})

    def do_POST(self):
        if not self.allowed() or self.headers.get("X-FieldLens") != "1":
            return self.send(403, {"error": "Use the local notebook."})
        app = self.server.notebook
        try:
            request = urlsplit(self.path)
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= (LIMIT if request.path == "/analyze" else 2048):
                return self.send(413, {"error": "File exceeds the size limit."})
            data = self.rfile.read(length)
            if len(data) != length:
                raise ValueError("Incomplete upload.")
            if request.path == "/review":
                app.save(json.loads(data))
                return self.send(200, app.history())
            if request.path != "/analyze":
                return self.send(404, {"error": "Unknown action."})
            params = parse_qs(request.query, keep_blank_values=True)
            point = None
            if "x" in params or "y" in params:
                point = int(params["x"][0]), int(params["y"][0])
            result = app.analyze(params["sample"][0], data, point)
        except (ValueError, KeyError, RecursionError, TimeoutError):
            return self.send(400, {"error": "Check the review or selection. Images must be JPEG or PNG up to 16 MP."})
        except sqlite3.Error:
            return self.send(500, {"error": "Cannot save to the local review database."})
        self.send(200, result)


def serve(port, photos=False):
    PRIVATE.mkdir(parents=True, exist_ok=True)
    with HTTPServer(("127.0.0.1", port), Handler) as server:
        db = sqlite3.connect(PRIVATE / "reviews.sqlite3")
        try:
            server.notebook = Notebook(db, photos)
            print(f"FieldLens ready at http://127.0.0.1:{server.server_port}/  (Ctrl+C to stop)", flush=True)
            server.serve_forever()
        finally:
            db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--photo-references", action="store_true", help="Use private provisional references for uploads")
    args = parser.parse_args()
    try:
        serve(args.port, args.photo_references)
    except KeyboardInterrupt:
        pass
    except ImportError:
        raise SystemExit("Run with a local Python interpreter that has Pillow.") from None
    except (OSError, ValueError, OverflowError, KeyError, sqlite3.Error):
        raise SystemExit("Check the local port, private inputs and database permissions.") from None
