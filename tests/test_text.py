from sermon_translator import glossary
from sermon_translator.config import Settings
from sermon_translator.filters import AsrResult, clean
from sermon_translator.mt.prompt import clean_output, system_prompt, user_message


def test_glossary_parse_and_prompts():
    entries = glossary.parse("# c\n목사님 = Pastor = 牧師\n\nbad line\n아멘 = Amen\n")
    assert [(e.ko, e.en, e.ja) for e in entries] == [("목사님", "Pastor", "牧師"), ("아멘", "Amen", "")]
    default = glossary.parse(glossary.DEFAULT_GLOSSARY_TEXT)
    assert len(default) > 25
    wp = glossary.whisper_prompt(default)
    assert wp.startswith("오늘 말씀은") and len(wp) <= 202
    assert "- 집사님 → Deacon" in glossary.translator_rules(default, "en")
    # Japanese column is optional: entries without it are left out of Japanese rules
    assert "아멘" not in glossary.translator_rules(entries, "ja")


def test_hallucination_filter():
    assert clean(AsrResult("시청해주셔서 감사합니다.")) is None
    assert clean(AsrResult("구독과 좋아요 부탁드립니다")) is None
    assert clean(AsrResult("아멘 아멘 아멘 아멘 아멘 아멘 아멘")) is None
    assert clean(AsrResult("음... 어...")) is None
    assert clean(AsrResult("하나님은 사랑이십니다", no_speech_prob=0.9, avg_logprob=-1.5)) is None
    assert clean(AsrResult("  하나님은   사랑이십니다 ")) == "하나님은 사랑이십니다"
    assert clean(AsrResult("오늘 함께 읽을 말씀은"), previous_text="오늘 함께 읽을 말씀은") is None


def test_prompt_and_output_cleaning():
    gloss = glossary.parse("권사님 = Kwonsa (Deaconess)\n집사님 = Deacon\n가나안 = Canaan")
    sp = system_prompt("en")
    assert "[skip]" in sp and "권사님" not in sp  # stable instructions only (cacheable)
    um = user_message("권사 님들께 감사드립니다", [("가나안 땅으로", "to the land of Canaan")], "en", gloss)
    # only the terms that occur (here or in the previous chunks), spacing ignored
    assert "- 권사님 → Kwonsa (Deaconess)" in um and "- 가나안 → Canaan" in um and "집사님" not in um
    assert "KO: 가나안 땅으로\nEN: to the land of Canaan" in um and um.endswith("KO: 권사 님들께 감사드립니다")
    assert "Glossary terms" not in user_message("오늘 말씀", [], "en", gloss)
    assert clean_output('EN: "God loves you."', "en") == "God loves you."
    assert clean_output("[skip]", "en") == ""


def test_settings_roundtrip(tmp_path):
    s = Settings()
    assert (s.asr_backend, s.mt_backend) == ("local", "claude")
    s.update({"mode": "local", "target_langs": ["en", "ja", "xx"], "bogus": 1})
    assert (s.asr_backend, s.mt_backend) == ("local", "ollama")
    assert s.target_langs == ["en", "ja"]
    s.update({"mode": "nonsense"})
    assert s.mode == "hybrid"
    p = tmp_path / "s.json"
    s.save(p)
    assert Settings.load(p).to_dict() == s.to_dict()


def test_big_glossary_stays_small_per_request():
    from sermon_translator.mt.prompt import relevant_terms, user_message
    big = [glossary.Entry(f"용어{i}", f"term {i}") for i in range(5000)] + [glossary.Entry("가나안", "Canaan")]
    um = user_message("가나안 땅", [], "en", big)
    assert um.count("→") == 1 and len(um) < 300
    # longest match first, and the cap holds even if a passage hits many terms
    text = " ".join(f"용어{i}" for i in range(200))
    assert len(relevant_terms(big, [text], "en")) == 60


def test_short_terms_only_match_whole_words():
    from sermon_translator.mt.prompt import relevant_terms
    g = [glossary.Entry(k, v) for k, v in (("함", "Ham"), ("셋", "Seth"), ("에서", "Esau"), ("무", "radish"), ("롯", "Lot"))]
    everyday = ["우리가 함께 셋째 주일에 집에서 무엇보다 기도합니다"]
    assert relevant_terms(g, everyday, "en") == []
    names = [e.en for e in relevant_terms(g, ["셈과 함과 야벳, 그리고 롯의 아내"], "en")]
    assert set(names) == {"Ham", "Lot"}  # name, or name + particle


def test_translator_notes_stay_off_the_audience_screen():
    from sermon_translator.mt.prompt import split_notes
    assert split_notes(clean_output("God loves you.\nNOTE: 은혜 was probably misheard.", "en")) == \
        ("God loves you.", "은혜 was probably misheard.")
    assert split_notes(clean_output("Let us pray (likely misheard: 기도).", "en"))[0] == "Let us pray."
    assert split_notes(clean_output("We give thanks.\n\n**Note:** maybe 감사.", "en")) == ("We give thanks.", "maybe 감사.")
    assert split_notes(clean_output("Read John 3:16 (NIV).", "en")) == ("Read John 3:16 (NIV).", "")
    assert clean_output("[skip]\n\nOnly filler sounds.", "en") == ""


def test_sermon_passage_and_topic_reach_the_prompts():
    from sermon_translator.mt.prompt import system_prompt
    plain = system_prompt("en")
    sp = system_prompt("en", sermon={"passage": "히브리서 10:19-25", "topic": "믿음으로 나아가자"})
    assert sp.startswith(plain) and "Scripture passage: 히브리서 10:19-25" in sp and "Topic: 믿음으로 나아가자" in sp
    assert system_prompt("en", sermon={"passage": "", "topic": ""}) == plain  # optional
    # speech recognition gets the Korean passage instead of the generic example sentence
    lead = glossary.sermon_lead("히브리서 10:19-25", "믿음으로 나아가자")
    assert lead.startswith("오늘 말씀은 히브리서 10:19-25입니다.") and "믿음으로 나아가자" in lead
    assert glossary.whisper_prompt([glossary.Entry("히브리서", "Hebrews")], lead=lead).startswith(lead + "히브리서")
    assert glossary.sermon_lead("Hebrews 10:19-25", "Drawing near") == glossary.sermon_lead()  # English: not for Whisper


def test_comments_about_speech_recognition_never_reach_the_audience():
    from sermon_translator.mt.prompt import split_notes
    for junk in ("The speech recogniser picked up *($*U(* which has no meaning.",
                 "The speech recognizer seems to have garbled this chunk.",
                 "This appears to be noise from the recording.",
                 "*($*U(*",
                 "I'm sorry, this cannot be translated."):
        assert clean_output(junk, "en") == "", junk
    caption, note = split_notes(clean_output(
        "God is faithful. The transcription here is unclear, possibly 은혜.", "en"))
    assert caption == "God is faithful." and "transcription" in note
    # Ordinary sermon sentences are left alone.
    for fine in ("It seems God is far away, but He is near.", "Sorry is not enough; we must repent.",
                 "The Korean church prayed through the night."):
        assert split_notes(clean_output(fine, "en")) == (fine, ""), fine


def test_people_become_names_for_speech_and_translation():
    text = ("@ 최 / 유진 / 목사님 = Yujin / Choi\n@ 김 / 은혜 = Grace / Kim\n"
            "목사님 = Pastor\n은혜 = grace\n")
    people = glossary.parse_people(text)
    assert [(p.ko_full, p.en_full) for p in people] == [("최유진", "Yujin Choi"), ("김은혜", "Grace Kim")]
    assert len(glossary.parse(text)) == 2  # people lines are not terms
    entries = glossary.person_entries(people, glossary.parse(text))
    table = {e.ko: (e.en, e.exact) for e in entries}
    assert table["최유진 목사님"] == ("Pastor Yujin Choi", True)
    assert table["최 목사님"] == ("Pastor Choi", True)
    assert table["최유진"] == ("Yujin Choi", True)
    assert table["유진"] == ("Yujin", False)
    assert "은혜" not in table  # a given name that is also a glossary word stays "grace"
    # Full names come first in the speech-recognition hint, once each.
    prompt = glossary.whisper_prompt(entries + glossary.parse(text))
    assert "최유진 목사님, 김은혜, 목사님" in prompt and "최 목사님" not in prompt
    # Round trip through the file format.
    again = glossary.serialize(glossary.parse(text), people)
    assert glossary.parse_people(again) == people and len(glossary.parse(again)) == 2

    from sermon_translator.mt.protect import protect
    protected, mapping = protect("최 목사님께서 최유진 목사님과 함께", entries, "en")
    assert sorted(mapping.values()) == ["Pastor Choi", "Pastor Yujin Choi"]
