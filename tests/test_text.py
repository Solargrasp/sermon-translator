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
    sp = system_prompt("en", glossary.parse("권사님 = Kwonsa (Deaconess)"))
    assert "권사님 → Kwonsa (Deaconess)" in sp and "[skip]" in sp
    um = user_message("새 문장", [("이전", "Previous")], "en")
    assert "KO: 이전\nEN: Previous" in um and um.endswith("KO: 새 문장")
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
