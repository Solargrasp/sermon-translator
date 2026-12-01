from fastapi.testclient import TestClient

from sermon_translator import glossary
from sermon_translator.config import Settings
from sermon_translator.mt.protect import protect, restore, translate
from sermon_translator.server import Controller, create_app

GLOSS = glossary.parse("""
! 새생명교회 = New Life Church = 新生命教会
! 김영수 목사님 = Pastor Young-soo Kim
! 주님 = the Lord
목사님 = Pastor
""")


def test_parse_and_serialize_roundtrip():
    assert [(e.ko, e.exact) for e in GLOSS] == [("새생명교회", True), ("김영수 목사님", True),
                                                ("주님", True), ("목사님", False)]
    text = glossary.serialize(GLOSS + [glossary.Entry("", "ignored"), glossary.Entry("a = b", "c")])
    again = glossary.parse(text)
    assert [(e.ko, e.en, e.ja, e.exact) for e in again][:4] == [(e.ko, e.en, e.ja, e.exact) for e in GLOSS]
    assert again[4].ko == "a b"  # '=' can't break the file format


def test_protect_longest_match_flexible_spacing_and_reuse():
    text, mapping = protect("김영수목사님이 새생명교회에서 말씀하셨고 새생명교회 성도들이 목사님께", GLOSS, "en")
    # "김영수목사님" matched despite the missing space; generic 목사님 left for the translator
    assert text == "[[1]]이 [[2]]에서 말씀하셨고 [[2]] 성도들이 목사님께"
    assert mapping == {"1": "Pastor Young-soo Kim", "2": "New Life Church"}


def test_protect_skips_entries_without_target_language():
    text, mapping = protect("김영수 목사님", GLOSS, "ja")  # no Japanese given for this row
    assert mapping == {} and text == "김영수 목사님"
    text, mapping = protect("새생명교회", GLOSS, "ja")
    assert mapping == {"1": "新生命教会"}


def test_restore_fills_placeholders_and_capitalizes_sentence_start():
    m = {"1": "the Lord", "2": "New Life Church"}
    assert restore("[[1]] is faithful to [[ 2 ]].", m) == "The Lord is faithful to New Life Church."
    assert restore("We trust [[1]].", m) == "We trust the Lord."
    assert restore("Stray [[9]] removed.", m) == "Stray removed."


class EchoEngine:
    """Pretends to translate: keeps placeholders, like the real prompt asks."""
    def translate(self, text, context, lang, gloss):
        assert "새생명교회" not in text  # the model never sees exact terms
        return text.replace("에서 예배합니다", " worships at").replace("[[1]] worships at", "We worship at [[1]]")


def test_translate_wrapper_end_to_end():
    out = translate(EchoEngine(), "새생명교회에서 예배합니다", [], "en", GLOSS)
    assert out == "We worship at New Life Church"


def test_glossary_api_accepts_table_rows():
    controller = Controller(Settings(save_transcripts=False))
    client = TestClient(create_app(controller))
    with client:
        r = client.post("/api/glossary", json={"entries": [
            {"ko": "새생명교회", "en": "New Life Church", "ja": "", "exact": True},
            {"ko": "목장", "en": "cell group", "ja": "小グループ", "exact": False},
            {"ko": "", "en": "", "ja": "", "exact": False},
        ]}).json()
        assert [(e["ko"], e["exact"]) for e in r["entries"]] == [("새생명교회", True), ("목장", False)]
        assert "! 새생명교회 = New Life Church" in client.get("/api/glossary").json()["text"]


def test_save_file_endpoint_is_local_only(tmp_path):
    controller = Controller(Settings(save_transcripts=False))
    saved = {}

    def fake_save(name, data):
        saved[name] = data
        return str(tmp_path / name)

    app = create_app(controller)
    local = TestClient(app, client=("127.0.0.1", 50000))
    remote = TestClient(app, client=("192.168.0.42", 50000))  # e.g. a phone on church Wi-Fi
    with local, remote:
        assert local.post("/api/save-file", json={"filename": "g.csv", "content": "x"}).json() == {"desktop": False}
        controller.save_file = fake_save
        r = local.post("/api/save-file", json={"filename": "../../evil", "content": "﻿Korean,English\r\n"}).json()
        assert r["desktop"] and r["path"].endswith("evil.csv")  # path parts stripped, .csv enforced
        assert saved["evil.csv"].startswith(b"\xef\xbb\xbf")     # UTF-8 BOM kept for Excel
        assert remote.post("/api/save-file", json={"filename": "g.csv", "content": "x"}).status_code == 403
