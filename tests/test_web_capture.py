"""Self-check web_capture (tanpa kamera). Jalankan: python tests/test_web_capture.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import web_capture as wc  # noqa: E402

cur = {"exposure_ms": 3.0, "interval_s": 1.0, "slowmo_s": 3.0, "notes": {"lens": "", "aperture": "", "focus": ""}}
ok, err = wc.parse_settings({"exposure_ms": "2.5", "interval_s": "0.5", "lens": " 35mm ", "aperture": "f/4"}, cur)
assert not err and ok["exposure_ms"] == 2.5 and ok["interval_s"] == 0.5 and ok["notes"]["lens"] == "35mm"
assert ok["notes"]["focus"] == ""  # field yang tidak dikirim tetap nilai lama
for bad in ({"exposure_ms": "abc"}, {"exposure_ms": "0"}, {"exposure_ms": "5000"}, {"interval_s": "0.01"},
            {"slowmo_s": "0.1"}, {"slowmo_s": "60"}):
    assert wc.parse_settings(bad, cur)[0] is None, bad
assert len(wc.parse_settings({"lens": "x" * 500}, cur)[0]["notes"]["lens"]) == wc.NOTE_MAX_LEN

c = wc.app.test_client()
assert c.get("/").status_code == 200
assert c.post("/settings", data={"exposure_ms": "9999"}).status_code == 400
assert c.post("/settings", data={"exposure_ms": "4", "lens": "35mm"}).json["ok"]
assert wc.state["exposure_dirty"] and wc.state["notes"]["lens"] == "35mm"
assert c.post("/action/start").json["ok"] and wc.state["auto"]
assert c.post("/action/stop").json["ok"] and not wc.state["auto"]
assert c.post("/action/snapshot").json["ok"] and wc.state["snapshot"]
assert c.post("/action/hapus").status_code == 404
assert c.post("/action/rec_slowmo").json["ok"] and wc.state["rec_request"] == "slowmo"
wc.state["rec_mode"] = "normal"
assert c.post("/action/rec_normal").status_code == 409  # one recording at a time
assert c.post("/action/rec_stop").json["ok"] and wc.state["rec_request"] == "stop"
wc.state["rec_mode"] = ""
assert c.get("/status").json["notes"]["lens"] == "35mm"
print("OK")
