"""Collections of recordings, saved in collections.json next to settings.json."""
import json

import pytest

import library


@pytest.fixture
def lib():
    return library.Library()


def test_collections_are_saved_next_to_the_settings(lib, settings):
    lib.add_collection("  Giriş   testleri ")
    assert lib.names() == ["Giriş testleri"]
    assert json.loads(settings.with_name("collections.json").read_text(encoding="utf-8"))["collections"][0]["name"] == "Giriş testleri"
    assert library.Library().names() == ["Giriş testleri"]


@pytest.mark.parametrize("name", ["İzmir", "izmir", "IZMIR", "ızmır"])
def test_names_are_unique_ignoring_case_and_turkish_i(lib, name):
    lib.add_collection("İzmir")
    with pytest.raises(ValueError, match="zaten var"):
        lib.add_collection(name)


def test_names_must_be_short_and_not_empty(lib):
    with pytest.raises(ValueError, match="boş olamaz"):
        lib.add_collection("   ")
    with pytest.raises(ValueError, match="en fazla 40"):
        lib.add_collection("x" * 41)


def test_rename_keeps_recordings_and_allows_a_case_change(lib, tmp_path):
    lib.add_collection("giriş")
    lib.add("giriş", tmp_path / "a.json")
    assert lib.rename_collection("giriş", "Giriş") == "Giriş"
    assert lib.recordings("Giriş") == [(tmp_path / "a.json").resolve()]


def test_recordings_are_kept_once_by_their_full_path(lib, tmp_path, monkeypatch):
    lib.add_collection("A")
    assert lib.add("A", tmp_path / "a.json") is True
    monkeypatch.chdir(tmp_path)
    assert lib.add("A", "a.json") is False  # the same file through a relative path
    assert lib.containing(tmp_path / "a.json") == ["A"]
    lib.remove("A", tmp_path / "a.json")
    assert lib.recordings("A") == []


def test_removing_a_collection_leaves_the_files(lib, tmp_path):
    file = tmp_path / "a.json"
    file.write_text("{}")
    lib.add_collection("A")
    lib.add("A", file)
    lib.remove_collection("A")
    assert lib.names() == [] and file.exists()


def test_a_broken_file_starts_empty(settings):
    settings.parent.mkdir(parents=True)
    settings.with_name("collections.json").write_text("{not json")
    assert library.Library().names() == []


def test_listeners_hear_every_change(lib):
    heard = []
    lib.on_change(lambda: heard.append(True))
    lib.add_collection("A")
    lib.rename_collection("A", "B")
    assert len(heard) == 2
