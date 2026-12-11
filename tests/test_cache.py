import time

from repotwin.cache import DiskCache


def test_roundtrip_and_unicode(tmp_path):
    c = DiskCache(tmp_path)
    c.set("ns", "k1", {"text": "привет", "n": [1, 2]})
    assert c.get("ns", "k1") == {"text": "привет", "n": [1, 2]}
    assert c.get("ns", "missing") is None
    assert c.get("other", "k1") is None


def test_max_age(tmp_path, monkeypatch):
    c = DiskCache(tmp_path)
    c.set("ns", "k", 1)
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() + 100)
    assert c.get("ns", "k", max_age=50) is None
    assert c.get("ns", "k", max_age=500) == 1


def test_disabled_and_corrupt(tmp_path):
    off = DiskCache(tmp_path, enabled=False)
    off.set("ns", "k", 1)
    assert off.get("ns", "k") is None
    on = DiskCache(tmp_path)
    on.set("ns", "k", 1)
    on._path("ns", "k").write_text("{not json")
    assert on.get("ns", "k") is None
