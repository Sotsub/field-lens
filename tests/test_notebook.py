import csv
from http.client import HTTPConnection
from http.server import HTTPServer
from importlib.util import find_spec
from io import BytesIO, StringIO
import json
import sqlite3
from threading import Thread
import unittest

from field_lens.notebook import COLUMNS, Handler, LIMIT, Notebook, decode
from field_lens.specimens import render


@unittest.skipUnless(find_spec("PIL"), "illustrated notebook requires local Pillow")
class NotebookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = sqlite3.connect(":memory:", check_same_thread=False)
        cls.addClassCleanup(cls.db.close)
        cls.app = Notebook(cls.db)
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        cls.server.notebook = cls.app
        cls.addClassCleanup(cls.server.server_close)
        thread = Thread(target=cls.server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path, body=None, status=200, **headers):
        conn = HTTPConnection(*self.server.server_address, timeout=15)
        try:
            conn.request("GET" if body is None else "POST", path, body,
                         {"X-FieldLens": "1", **headers})
            response = conn.getresponse()
            content = response.read()
            self.assertEqual(response.status, status, content[:120])
            if response.getheader("Content-Type") == "application/json":
                return json.loads(content)
            return content.decode("utf-8")
        finally:
            conn.close()

    def test_static_assets_and_origin_checks(self):
        for path in ("/", "/app.js", "/style.css"):
            self.assertTrue(self.request(path))
        self.request("/data/private/photo_inventory.csv", status=404)
        self.request("/state", status=403, Host="example.invalid")
        self.request("/review", b"{}", status=403, Origin="https://example.invalid")
        self.request("/review", b"{}", status=403, **{"X-FieldLens": "0"})

    def test_rendered_pair_and_evaluation(self):
        sun, sun_ref = render("c4", "sun")
        shade, shade_ref = render("c4", "shade")
        self.assertEqual(sun_ref, shade_ref)
        self.assertNotEqual(sun.tobytes(), shade.tobytes())
        state = self.request("/state")
        self.assertEqual(len(state["scores"]), 4)
        self.assertEqual(len(state["cases"]), 5)
        scores = [r["distance"] for r in state["cases"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        for r in state["scores"]:
            self.assertEqual((r["images"], r["plants"]), (2, 2))
            self.assertEqual(r["unfamiliar"], int(r["lighting"] == "shade"))
            self.assertTrue(0 <= r["macro_f1"] <= 1)
            self.assertTrue(0 <= r["iou"] <= 1)

    def test_prediction_and_point(self):
        result = self.request("/analyze?sample=s08", b"")
        self.assertEqual(result["nearest"]["label"], "cassava")
        self.assertTrue(result["mask"].startswith("data:image/png;base64,"))
        self.assertGreater(result["pixels"], 0)
        empty = self.request("/analyze?sample=s08&x=0&y=0", b"")
        self.assertEqual((empty["label"], empty["reason"]), ("review", "empty_mask"))
        self.assertIsNone(empty["nearest"])
        self.request("/analyze?sample=s08&x=256&y=0", b"", 400)
        self.request("/analyze?sample=s08&x=1", b"", 400)

    def test_upload_is_bounded_and_metadata_free(self):
        from PIL import Image, PngImagePlugin

        info = PngImagePlugin.PngInfo()
        info.add_text("Comment", "private")
        buf = BytesIO()
        Image.new("RGB", (50, 40), "white").save(buf, "PNG", pnginfo=info)
        self.assertFalse(decode(buf.getvalue()).info)
        result = self.request("/analyze?sample=upload", buf.getvalue())
        self.assertEqual(result["label"], "review")
        self.assertEqual(result["pixels"], 0)
        self.request("/analyze?sample=upload", b"bad", 400)
        self.request("/analyze?sample=upload", b"", 413, **{"Content-Length": str(LIMIT + 1)})
        self.request("/analyze?sample=unknown", b"", 400)

    def test_correction_and_allowlisted_export(self):
        data = self.request("/analyze?sample=s09", b"")
        form = dict(token=data["token"], correction="=1+2", lighting="sun", overlap=True)
        self.request("/review", json.dumps(form), 400)
        form.update(correction="uncertain", prediction="fabricated")
        result = self.request("/review", json.dumps(form))[0]
        self.assertEqual(result["prediction"], data["label"])
        self.assertEqual(result["lighting"], "shade")
        self.assertEqual(result["overlap"], "yes")
        self.request("/review", json.dumps(form), 400)
        reader = csv.DictReader(StringIO(self.request("/reviews.csv")))
        self.assertEqual(tuple(reader.fieldnames), COLUMNS)
        self.assertNotIn("fingerprint", reader.fieldnames)
        self.assertEqual(next(reader)["correction"], "uncertain")

    def test_jpeg_upload_never_claims_verified_identity(self):
        buf = BytesIO()
        render("c4", "sun")[0].save(buf, "JPEG")
        result = self.request("/analyze?sample=upload", buf.getvalue())
        self.assertEqual(result["label"], "review")
        self.assertTrue(result["reason"])
        self.assertIsNotNone(result["nearest"])
