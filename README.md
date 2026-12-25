<img src="packaging/icon.png" width="96" alt="">

# Beatreel

Turns the video of a beat into vertical reels for Instagram. Paste a YouTube link (or choose the original file): the app listens to the track and suggests the 5 best moments, always cut on the beat. Export ready-to-post reels with no watermark and no limits.

**[Download for Windows](https://github.com/albertomercurio/beatreel/releases/latest/download/BeatreelSetup.exe)** · **[Download for Mac](https://github.com/albertomercurio/beatreel/releases/latest/download/Beatreel-Mac.dmg)** (Apple chips only, M1 or later)

## Installation

There is nothing else to install: everything is inside the app.

### Windows 10 and 11

1. Download `BeatreelSetup.exe` and open it.
2. Windows may show **"Windows protected your PC"**. This happens because the app has no digital signature, which costs money. Click **More info**, then **Run anyway**.
3. When it finishes, the Beatreel icon is on your desktop.

To update, download the new `BeatreelSetup.exe` and open it. Your settings are kept.

### Mac

1. Open `Beatreel-Mac.dmg` and drag Beatreel to the Applications folder.
2. Open Beatreel. The Mac will say it can't verify it: click **Done**.
3. Go to **System Settings → Privacy & Security**, scroll down and click **Open Anyway**. You only need to do this once.

## How to use it

1. The first time, enter your Instagram profile and producer name. They go on the videos and in the caption.
2. Paste the video link, or drag the file into the window. The original file gives better quality.
3. After a few seconds you see the suggested moments. Click one to play it.
4. Adjust the reel if you like:
   - the arrows move it one bar at a time, or you can drag the colored area on the waveform;
   - choose 4, 8, 12 or 16 bars;
   - **Whole video** shows the full picture on a blurred background, **Full screen** crops it to vertical;
   - title, subtitle and signature can be edited.
5. **Export the best 2** creates two reels right away. **Export this reel** creates only the selected one.

Reels are saved in the **Beatreel** folder inside **Videos** (**Movies** on Mac), along with a text file containing the caption to paste on Instagram.

## If something goes wrong

- **YouTube won't download the video.** YouTube changes often, and Beatreel updates its downloader by itself. Try again later, or use the original file.
- **The cuts are off the beat.** Click the BPM value at the top and correct it.
- **The first time is slower.** With the first link, the app downloads a 20-40 MB component.

Use Beatreel with videos that are yours or that you have permission to use.

## How it picks the moments

A small neural network ([beat-this](https://github.com/CPJKU/beat_this)) finds the beats. Everything after that is calculated: for each group of bars it measures energy, bass, repetition, section changes and drops, gives a score, and discards moments that are too similar to each other. It all happens on your computer. The app only goes online to download the video from YouTube and to update yt-dlp.

## Development

Python engine (`engine/`), React interface (`ui/`), window made with pywebview. You need [uv](https://docs.astral.sh/uv/) and Node 22.

```bash
uv sync --group build
uv run python packaging/fetch_model.py
npm --prefix ui ci && npm --prefix ui run build
uv run python -m beatreel.main
```

`uv run pytest` runs the tests. A `v*` tag builds, checks and publishes the installers.

[MIT](LICENSE) license. Third-party components: [THIRD-PARTY-LICENSES.md](THIRD-PARTY-LICENSES.md).
