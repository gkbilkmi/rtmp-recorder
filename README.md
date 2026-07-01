**English** | [中文](README.zh-CN.md)

<div align="center">

# ⏺ Stream Recorder

Windows stream recorder · RTMP / HTTP-FLV / RTSP · segmented MP4

<br>

<img src="assets/screenshot.jpg" alt="Stream Recorder" width="700">

<br>

![Platform](https://img.shields.io/badge/platform-Windows_10%2B-0078D6?style=for-the-badge&logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green?style=for-the-badge)

</div>

---

## Download

Get `rtmp_recorder_app.exe` from [Releases](https://github.com/gkbilkmi/rtmp-recorder/releases). No Python install required.

## Usage

Double-click `dist\rtmp_recorder_app.exe`, or run `run.bat`.

1. Enter the stream URL and choose a save folder
2. Set segment duration and segment count
3. Start recording

### Shortcuts

| Key | Action |
|-----|--------|
| `Ctrl` + `Enter` | Start recording |
| `Esc` | Stop recording |

If there is no exe yet, run `build.bat` — it creates the venv, installs dependencies, and packages the app.

Settings are saved as `rtmp_recorder_config.json` next to the executable. Output files are named `output_YYYYMMDD_HHMMSS_0001.mp4`.

---

## Development

```bat
python -m venv _build_venv
_build_venv\Scripts\pip install -r requirements.txt
build.bat
```

Or run from source:

```bat
_build_venv\Scripts\python rtmp_recorder_app.py
```

---

## License

[MIT](LICENSE)
