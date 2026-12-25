import subprocess
import time
from pathlib import Path

import pytest
from conftest import BAR, BPM
from fastapi.testclient import TestClient

from beatreel import render
from beatreel.ingest import ffmpeg
from beatreel.server import create_app


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    patch = pytest.MonkeyPatch()
    patch.setenv("BEATREEL_DATA", str(tmp_path_factory.mktemp("dati")))
    patch.setenv("BEATREEL_OUTPUT", str(tmp_path_factory.mktemp("reel")))
    with TestClient(create_app("chiave"), headers={"X-Beatreel": "chiave"}) as c:
        yield c
    patch.undo()


@pytest.fixture(scope="module")
def project(client, beat, tmp_path_factory):
    """Video 4:3 con bande nere e un nome difficile, caricato come farebbe l'interfaccia."""
    video = tmp_path_factory.mktemp("v") / "in.mp4"
    subprocess.run([
        ffmpeg(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=640x400:r=25:d=77",
        "-i", str(beat[1]), "-vf", "pad=640:480:0:40", "-c:v", "libx264", "-preset", "ultrafast", "-shortest", str(video),
    ], check=True)
    name = 'ARTISTA TYPE BEAT - "Più è" (Prod. XYZ) 140 bpm.mp4'
    path = client.post("/api/upload", params={"name": name}, content=video.read_bytes()).json()["path"]
    pid = client.post("/api/projects", json={"source": path}).json()["id"]
    for _ in range(600):
        state = client.get(f"/api/projects/{pid}").json()
        if state["stage"] == "error" or state["proxy"] or state["proxy_error"]:
            break
        time.sleep(0.1)
    assert state["stage"] == "ready", state
    assert state["proxy"], state
    return state


def _duration(path):
    text = subprocess.run([ffmpeg(), "-i", str(path)], capture_output=True, text=True, errors="replace").stderr
    h, m, s = text.split("Duration: ")[1].split(",")[0].split(":")
    return int(h) * 3600 + int(m) * 60 + float(s), text


def test_long_file_names_keep_everything_useful(client):
    name = "ARTISTA x ALTRO TYPE BEAT - " + "Titolo lunghissimo " * 5 + "(Prod. XYZ) 140 bpm.mp4"
    path = client.post("/api/upload", params={"name": name}, content=b"x").json()["path"]
    assert path.endswith("140 bpm.mp4")


def test_other_pages_are_refused(client):
    assert client.get("/api/settings", headers={"X-Beatreel": "sbagliata"}).status_code == 403


def test_project_reads_everything(project):
    assert project["grid"]["bpm"] == BPM
    assert project["texts"]["footer"] == "Prod. XYZ"
    assert "140 BPM" in project["texts"]["caption"]


def test_black_bars_are_removed(client, project):
    box = client.get(f"/api/projects/{project['id']}/layout").json()["video"]
    assert box["w"] == 1080 and abs(box["h"] - 675) <= 6  # 640x400, non 640x480


@pytest.mark.parametrize("layout", ["full", "crop"])
def test_export(client, project, layout):
    look = {"layout": layout, "title": "PIÙ È", "subtitle": "Artista type beat", "footer": "@profilo"}
    body = {"reels": [{"start_bar": 8, "bars": 4, **look}], "caption": "testo #typebeat"}
    began = time.time()
    job = client.post(f"/api/projects/{project['id']}/exports", json=body).json()
    while job["stage"] == "running":
        assert time.time() - began < 90, "ffmpeg non finisce"
        time.sleep(0.1)
        job = client.get(f"/api/exports/{job['id']}").json()
    assert job["stage"] == "ready", job
    seconds, info = _duration(job["files"][0])
    assert seconds == pytest.approx(4 * BAR, abs=0.05)
    assert "1080x1920" in info and "h264" in info and "aac" in info and "25 fps" in info


def test_picture_starts_with_the_sound(client, project):
    """Il taglio cade in punti diversi rispetto ai fotogrammi: il primo non deve mai mancare."""
    reels = [{"start_bar": b, "bars": 1, "layout": "crop"} for b in (0, 3, 5, 10, 17, 22)]
    job = client.post(f"/api/projects/{project['id']}/exports", json={"reels": reels}).json()
    while job["stage"] == "running":
        time.sleep(0.1)
        job = client.get(f"/api/exports/{job['id']}").json()
    assert len(job["files"]) == len(reels), job
    for path in job["files"]:
        seconds, info = _duration(path)
        video = next(line for line in info.splitlines() if "Video:" in line)
        assert ", start " not in video, video
        assert seconds == pytest.approx(BAR, abs=0.05)


def test_caption_edits_reach_the_file(client, project):
    body = {"reels": [{"start_bar": 8, "bars": 1}], "caption": "prima"}
    job = client.post(f"/api/projects/{project['id']}/exports", json=body).json()
    client.put(f"/api/exports/{job['id']}/caption", json={"caption": "durante è"})
    while job["stage"] == "running":
        time.sleep(0.1)
        job = client.get(f"/api/exports/{job['id']}").json()
    text = Path(job["folder"]) / "testo per Instagram.txt"
    assert text.read_text(encoding="utf-8-sig") == "durante è\n"
    client.put(f"/api/exports/{job['id']}/caption", json={"caption": "dopo"})
    assert text.read_text(encoding="utf-8-sig") == "dopo\n"


def test_export_past_the_end_is_refused(client, project):
    reel = {"start_bar": project["grid"]["n_bars"] - 2, "bars": 8}
    reply = client.post(f"/api/projects/{project['id']}/exports", json={"reels": [reel]})
    assert reply.status_code == 422


def test_only_exported_files_can_be_opened(client, tmp_path):
    assert client.post("/api/open", json={"path": str(tmp_path)}).status_code == 404


def test_tempo_can_be_corrected(client, project):
    assert client.put(f"/api/projects/{project['id']}/tempo", json={"bpm": 70}).json()["grid"]["bpm"] == 70
    assert client.put(f"/api/projects/{project['id']}/tempo", json={"bpm": 140}).json()["grid"]["bpm"] == 140


def test_settings_are_cleaned_and_kept(client):
    sent = client.get("/api/settings").json() | {"handle": "https://www.instagram.com/profilo/", "color": "rosso"}
    client.put("/api/settings", json=sent)
    saved = client.get("/api/settings").json()
    assert saved["handle"] == "@profilo" and saved["color"] == "#ffffff" and saved["configured"]


def test_long_titles_stay_inside():
    source = render.Source("x", 1920, 1080)
    long = render.Style(title="UN TITOLO DAVVERO LUNGHISSIMO CHE NON FINISCE MAI PIÙ", subtitle="a" * 120)
    box = render.overlay(source, long).getchannel("A").point(lambda v: 255 if v > 200 else 0).getbbox()
    assert box[0] >= render.MARGIN - 12 and box[2] <= render.W - render.MARGIN + 12
