import pytest

from beatreel.ingest import download_problem, IngestError, load, parse_bpm, parse_key, parse_title


@pytest.mark.parametrize("title, expected", [
    ('*FREE* Artist A X Artist B Type Beat - "NAME" (Prod XYZ)', ("NAME", "Artist A x Artist B", "XYZ")),
    ('*FREE* ARTIST A X ARTIST B - "NAME" (Prod. XYZ)', ("NAME", "ARTIST A x ARTIST B", "XYZ")),
    ("*FREE* ARTIST TYPE BEAT -  NAME (PROD. XYZ)", ("NAME", "ARTIST", "XYZ")),
    ("[FREE] Artist Type Beat - “Two Words” (prod. by XYZ)", ("Two Words", "Artist", "XYZ")),
    ("my final beat", ("my final beat", "", "")),
])
def test_title(title, expected):
    assert parse_title(title) == expected


@pytest.mark.parametrize("text, bpm, key", [
    ("Title (Prod XYZ) \n(C#m 130)\n", 130, "C#m"),
    ("Title\nGmin 135bpm\n", 135, "Gmin"),
    ("Title\nDm 150 BPM", 150, "Dm"),
    ("BPM: 92 Key: F#", 92, "F#"),
    ("Mp3: 24,99 Wave: 39,99 type beat 2025", None, None),
])
def test_bpm_and_key(text, bpm, key):
    assert (parse_bpm(text), parse_key(text)) == (bpm, key)


def test_missing_file(tmp_path):
    with pytest.raises(IngestError, match="File not found"):
        load(str(tmp_path / "missing.mp4"), tmp_path)


@pytest.mark.parametrize("detail, words", [
    ("ERROR: [youtube] aaa: This video is unavailable", "doesn't exist"),
    ("ERROR: [youtube] aaa: Private video. Sign in if you've been granted access", "is private"),
    ("ERROR: Unable to download webpage: [Errno 8] nodename nor servname provided", "connection"),
    ("ERROR: [youtube] aaa: Sign in to confirm you're not a bot", "original file"),
])
def test_download_problems_are_explained(detail, words):
    assert words in download_problem(detail)
