[English](README.md) | **中文**

<div align="center">

# ⏺ Stream Recorder

Windows 网络视频流录制工具 · RTMP / HTTP-FLV / RTSP · 自动分段 MP4

<br>

<img src="assets/screenshot.jpg" alt="Stream Recorder 界面" width="700">

<br>

![Platform](https://img.shields.io/badge/platform-Windows_10%2B-0078D6?style=for-the-badge&logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green?style=for-the-badge)

</div>

---

## 下载

前往 [Releases](https://github.com/gkbilkmi/rtmp-recorder/releases) 下载 `rtmp_recorder_app.exe`，解压后双击即可使用，无需安装 Python。

## 使用

双击 `dist\rtmp_recorder_app.exe`，或运行 `run.bat`。

1. 填写拉流地址、选择保存目录
2. 设置分段时长与段数
3. 开始录制

### 快捷键

| 快捷键 | 功能 |
|--------|------|
| `Ctrl` + `Enter` | 开始录制 |
| `Esc` | 停止录制 |

无 exe 时运行 `build.bat` 打包，脚本会自动创建虚拟环境、安装依赖并完成打包。

配置保存在程序目录 `rtmp_recorder_config.json`，输出文件 `output_YYYYMMDD_HHMMSS_0001.mp4`。

---

## 开发

```bat
python -m venv _build_venv
_build_venv\Scripts\pip install -r requirements.txt
build.bat
```

或直接运行源码：

```bat
_build_venv\Scripts\python rtmp_recorder_app.py
```

---

## License

[MIT](LICENSE)
