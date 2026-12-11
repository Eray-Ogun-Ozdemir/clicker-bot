"""What load_recording accepts and rejects, and how test data fills a recording."""
import json

import pytest

import flow_file
import playback

URL = "https://a.test/"


def load(tmp_path, steps, **fields):
    file = tmp_path / "flow.json"
    file.write_text(json.dumps({"url": URL, "viewport": {"width": 800, "height": 600}, "steps": steps, **fields}))
    return flow_file.load_recording(file)


def step(action, **fields):
    return {"action": action, "url": URL, "selector": fields.pop("selector", "#a"), **fields}


VALID = [
    step("click"), step("input", value="x"), step("select", values=["a", "b"]), step("keydown"),
    step("scroll", selector="", amount=-300), step("scroll"), step("hover"), step("hold", duration=1.5),
    step("dblclick"), step("rightclick"), step("press", selector="", key="Tab"), step("drag", to="#b"),
    step("wait", timeout=10), step("sleep", selector="", seconds=2),
    step("assert", kind="text", expected="Merhaba"), step("assert", kind="url", selector="", expected=URL),
    step("click", tab=2), step("close", selector="", tab=3), step("click", fallbacks=["#b", "html > body"]),
]


def test_every_step_type_loads(tmp_path):
    assert len(load(tmp_path, VALID)["steps"]) == len(VALID)


@pytest.mark.parametrize("bad, message", [
    (step("click", selector=""), "1. adımın (Tıklama) bilgileri eksik veya geçersiz."),
    (step("input"), "1. adımın (Yazı) bilgileri eksik veya geçersiz."),
    (step("select", values=[]), "1. adımın (Liste seçimi) bilgileri eksik veya geçersiz."),
    (step("scroll", selector="", amount=0), "1. adımın (Kaydırma) bilgileri eksik veya geçersiz."),
    (step("hold", duration=31), "1. adımın (Basılı tutma) bilgileri eksik veya geçersiz."),
    (step("press", key=" "), "1. adımın (Tuşa basma) bilgileri eksik veya geçersiz."),
    (step("drag"), "1. adımın (Sürükle-bırak) bilgileri eksik veya geçersiz."),
    (step("sleep", seconds=301), "1. adımın (Sabit bekleme) bilgileri eksik veya geçersiz."),
    (step("close", selector=""), "1. adımın (Sekmeyi kapat) bilgileri eksik veya geçersiz."),
    (step("close", selector="", tab=1), "1. adımın (Sekmeyi kapat) bilgileri eksik veya geçersiz."),
    (step("click", tab=0), "1. adımın sekme numarası geçersiz."),
    (step("click", tab="2"), "1. adımın sekme numarası geçersiz."),
    (step("click", tab=True), "1. adımın sekme numarası geçersiz."),
    (step("click", timeout=5), "1. adımın bekleme süresi geçersiz."),
    (step("click", fallbacks="#b"), "1. adımın yedek seçicileri geçersiz."),
    (step("click", fallbacks=["#b", " "]), "1. adımın yedek seçicileri geçersiz."),
    (step("click", fallbacks=["#b"] * 6), "1. adımın yedek seçicileri geçersiz."),
    (step("assert", kind="text", expected=""), "1. adımdaki doğrulama eksik."),
    ({"action": "click"}, "1. adım geçersiz."),
])
def test_invalid_steps_are_rejected(tmp_path, bad, message):
    with pytest.raises(ValueError) as error:
        load(tmp_path, [bad])
    assert str(error.value) == message


def test_invalid_timeout_and_test_data_are_rejected(tmp_path):
    with pytest.raises(ValueError, match="Zaman aşımı"):
        load(tmp_path, [step("click")], timeout=0)
    with pytest.raises(ValueError, match="test verisi geçersiz"):
        load(tmp_path, [step("click")], testData=[{"ad": 1}])


def test_variables_are_listed_and_filled():
    data = {"url": URL, "steps": [step("input", value="{{ ad }} {{soyad}}"), step("select", values=["{{renk}}"]),
                                  step("input", value="{{ad}}")]}
    assert flow_file.step_variables(data) == ["ad", "soyad", "renk"]
    filled = flow_file.fill_variables(data, {"ad": "Ada", "soyad": "Lovelace", "renk": "m"})
    assert [s.get("value", s.get("values")) for s in filled["steps"]] == ["Ada Lovelace", ["m"], "Ada"]
    assert data["steps"][0]["value"] == "{{ ad }} {{soyad}}"  # the recording itself is unchanged


def test_scenarios_need_every_value():
    data = {"url": URL, "steps": [step("input", value="{{ad}}")], "testData": [{"ad": "Ada"}, {}]}
    with pytest.raises(ValueError, match="2. senaryosunda değer eksik: ad"):
        flow_file.playback_cases(data)
    assert flow_file.playback_cases({"url": URL, "steps": [step("click")]}) == [(None, {"url": URL, "steps": [step("click")]})]


def test_a_recording_with_variables_needs_test_data():
    with pytest.raises(ValueError, match="değişken kullanıyor"):
        flow_file.playback_cases({"url": URL, "steps": [step("input", value="{{ad}}")]})


def test_overwrite_replaces_the_file_in_place(tmp_path):
    file = tmp_path / "flow.json"
    file.write_text("{}")
    flow_file.overwrite_recording(file, {"url": URL, "steps": []})
    assert json.loads(file.read_text(encoding="utf-8")) == {"url": URL, "steps": []}
    assert [p.name for p in tmp_path.iterdir()] == ["flow.json"]
    with pytest.raises(FileExistsError):
        flow_file.save_recording(file, {"url": URL, "steps": []})


def test_only_the_newest_failure_screenshots_are_kept(tmp_path):
    file = tmp_path / "giris.json"
    for minute in range(7):
        (tmp_path / f"giris-hata-20261129-1200{minute:02d}.png").write_bytes(b"")
    (tmp_path / "baska-hata-20261129-120000.png").write_bytes(b"")
    playback.prune_screenshots(file)
    kept = sorted(p.name for p in tmp_path.glob("giris-hata-*.png"))
    assert kept == [f"giris-hata-20261129-1200{m:02d}.png" for m in range(2, 7)]
    assert (tmp_path / "baska-hata-20261129-120000.png").exists()
