import cv2
import json
import sys
import time
import os
import threading
import ctypes
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime

import sv_ttk

CONFIG_FILENAME = "rtmp_recorder_config.json"
DEFAULT_SEGMENT_DURATION = "3600"
DEFAULT_SEGMENT_COUNT = "24"
STREAM_OPEN_TIMEOUT_MS = 15000
STREAM_READ_TIMEOUT_MS = 5000
RECONNECT_BASE_DELAY = 1
RECONNECT_MAX_DELAY = 10
PROGRESS_UPDATE_INTERVAL = 0.5

FONT = ("Microsoft YaHei UI", 10)
FONT_SM = ("Microsoft YaHei UI", 9)
FONT_TITLE = ("Microsoft YaHei UI", 15, "bold")
FONT_SECTION = ("Microsoft YaHei UI", 10, "bold")

COLOR_READY = "#0f7b0f"
COLOR_RECORDING = "#c42b1c"
COLOR_ACCENT = "#005fb8"
COLOR_HINT = "#6b7280"

THEME_BG = "#f3f3f3"
THEME_SURFACE = "#ffffff"
THEME_BORDER = "#e1e1e1"
THEME_FIELD = "#ffffff"
THEME_LOG_BG = "#fafafa"
THEME_TEXT = "#1c1c1c"
STATUS_READY_BG = "#dff6dd"
STATUS_RECORDING_BG = "#fde7e9"


def enable_windows_dpi_awareness():
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def apply_tk_scaling(root):
    try:
        dpi = root.winfo_fpixels("1i")
        root.tk.call("tk", "scaling", dpi / 72.0)
    except tk.TclError:
        pass


def get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_version():
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(os.path.join(getattr(sys, "_MEIPASS", ""), "VERSION"))
    candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "VERSION"))
    for path in candidates:
        if path and os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as f:
                    return f.read().strip()
            except OSError:
                continue
    return "0.0.0"


__version__ = get_version()


def get_icon_path():
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(os.path.join(getattr(sys, "_MEIPASS", ""), "assets", "icon.ico"))
    candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.ico"))
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def format_duration(seconds):
    if seconds < 60:
        return f"{seconds} 秒"
    if seconds < 3600:
        return f"{seconds // 60} 分钟"
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    if minutes:
        return f"{hours} 小时 {minutes} 分钟"
    return f"{hours} 小时"


def format_clock(seconds):
    seconds = max(0, int(seconds))
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def default_save_path():
    videos = os.path.join(os.path.expanduser("~"), "Videos")
    if os.path.isdir(videos):
        return videos
    return os.path.expanduser("~")


def is_valid_stream_url(url):
    lower = url.lower()
    return lower.startswith(("rtmp://", "rtmps://", "http://", "https://", "rtsp://"))


def open_stream_capture(url):
    if url.lower().startswith("rtsp://"):
        os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"
    cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
    cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, STREAM_OPEN_TIMEOUT_MS)
    cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, STREAM_READ_TIMEOUT_MS)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


def probe_stream(url):
    cap = open_stream_capture(url)
    try:
        if not cap.isOpened():
            return False, "无法打开拉流地址，请检查网络或地址是否正确"
        ret, _ = cap.read()
        if not ret:
            return False, "已连接但无法读取画面，流可能尚未推流"
        fps = cap.get(cv2.CAP_PROP_FPS)
        if fps <= 0:
            fps = 25
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        return True, f"连接成功: {width}x{height} @ {fps:.0f}fps"
    finally:
        cap.release()


class StreamRecorderApp:
    def __init__(self, root):
        self.root = root
        self.app_dir = get_app_dir()
        self.config_path = os.path.join(self.app_dir, CONFIG_FILENAME)
        config = self._load_config()
        self.root.title(f"Stream Recorder v{__version__}")
        saved_geometry = config.get("window_geometry")
        if saved_geometry:
            self.root.geometry(saved_geometry)
        else:
            w, h = 700, 700
            x = (self.root.winfo_screenwidth() - w) // 2
            y = (self.root.winfo_screenheight() - h) // 2
            self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(620, 600)
        self.root.configure(bg=THEME_BG)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._set_window_icon()
        self._setup_theme()

        self.stream_url = tk.StringVar(value=config.get("stream_url") or config.get("rtmp_url", ""))
        self.segment_duration = tk.StringVar(value=config.get("segment_duration", DEFAULT_SEGMENT_DURATION))
        self.segment_count = tk.StringVar(value=config.get("segment_count", DEFAULT_SEGMENT_COUNT))
        self.save_path = tk.StringVar(value=config.get("last_save_path") or default_save_path())
        self.status_text = tk.StringVar(value="就绪")
        self.progress_text = tk.StringVar(value="尚未开始录制")
        self.is_recording = False
        self.is_testing = False
        self.stop_event = threading.Event()
        self._form_widgets = []

        self._setup_ui()
        self._bind_shortcuts()
        self._update_segment_hint()
        self.segment_duration.trace_add("write", lambda *_: self._update_segment_hint())
        self.segment_count.trace_add("write", lambda *_: self._update_segment_hint())

        if not self.stream_url.get().strip():
            self._log("请填写拉流地址，选择保存目录后开始录制。")

    def _setup_theme(self):
        sv_ttk.set_theme("light")
        self.style = ttk.Style()
        self.bg = THEME_BG
        self.field_bg = THEME_FIELD

        self.style.configure("Title.TLabel", font=FONT_TITLE, background=THEME_SURFACE, foreground=THEME_TEXT)
        self.style.configure("Subtitle.TLabel", font=FONT_SM, foreground=COLOR_HINT, background=THEME_SURFACE)
        self.style.configure("Section.TLabel", font=FONT_SECTION, background=THEME_SURFACE, foreground=THEME_TEXT)
        self.style.configure("CardSection.TLabel", font=FONT_SECTION, background=THEME_FIELD, foreground=THEME_TEXT)
        self.style.configure("Hint.TLabel", font=FONT_SM, foreground=COLOR_HINT, background=THEME_FIELD)
        self.style.configure("Info.TLabel", font=FONT_SM, foreground=COLOR_ACCENT, background=THEME_FIELD)
        self.style.configure("Toolbar.TFrame", padding=0)
        self.style.configure("Accent.TButton", font=(FONT[0], 10, "bold"), padding=(24, 8))
        self.style.configure("TButton", padding=(16, 8))
        self.style.configure("TSeparator", background=THEME_BORDER)

    def _set_window_icon(self):
        icon_path = get_icon_path()
        if not icon_path:
            return
        try:
            self.root.iconbitmap(icon_path)
        except tk.TclError:
            pass

    def _load_config(self):
        if not os.path.isfile(self.config_path):
            return {}
        try:
            with open(self.config_path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_config(self):
        config = {
            "stream_url": self.stream_url.get().strip(),
            "segment_duration": self.segment_duration.get().strip() or DEFAULT_SEGMENT_DURATION,
            "segment_count": self.segment_count.get().strip() or DEFAULT_SEGMENT_COUNT,
            "window_geometry": self.root.geometry(),
        }
        last_save_path = self.save_path.get().strip()
        if last_save_path:
            config["last_save_path"] = last_save_path

        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except OSError as e:
            self._log(f"配置保存失败: {e}")

    def _bind_shortcuts(self):
        self.root.bind("<Control-Return>", lambda _event: self._start_recording())
        self.root.bind("<Escape>", lambda _event: self._stop_recording())

    def _on_close(self):
        if self.is_recording:
            if not messagebox.askyesno("确认退出", "正在录制中，确定要退出吗？"):
                return
            self.stop_event.set()
        else:
            self._save_config()
        self.root.destroy()

    def _card(self, parent, title, expand=False):
        wrapper = tk.Frame(parent, bg=THEME_BG)
        wrapper.pack(fill=tk.BOTH if expand else tk.X, expand=expand, pady=(0, 12))

        shell = tk.Frame(
            wrapper,
            bg=THEME_FIELD,
            highlightbackground=THEME_BORDER,
            highlightthickness=1,
        )
        shell.pack(fill=tk.BOTH if expand else tk.X, expand=expand)

        header = tk.Frame(shell, bg=THEME_FIELD, padx=16)
        header.pack(fill=tk.X, pady=(12, 0))
        ttk.Label(header, text=title, style="CardSection.TLabel").pack(anchor=tk.W)

        body = tk.Frame(shell, bg=THEME_FIELD, padx=16)
        body.pack(fill=tk.BOTH if expand else tk.X, expand=expand, pady=(8, 14))
        return body

    def _build_header(self, parent):
        bar = tk.Frame(parent, bg=THEME_SURFACE, highlightbackground=THEME_BORDER, highlightthickness=1)
        bar.pack(fill=tk.X)

        inner = tk.Frame(bar, bg=THEME_SURFACE, padx=20, pady=14)
        inner.pack(fill=tk.X)

        left = tk.Frame(inner, bg=THEME_SURFACE)
        left.pack(side=tk.LEFT, fill=tk.X, expand=True)

        title_row = tk.Frame(left, bg=THEME_SURFACE)
        title_row.pack(anchor=tk.W)
        ttk.Label(title_row, text="Stream Recorder", style="Title.TLabel").pack(side=tk.LEFT)
        ttk.Label(
            title_row,
            text="  ·  视频流录制",
            style="Subtitle.TLabel",
        ).pack(side=tk.LEFT, pady=(4, 0))

        ttk.Label(
            left,
            text="RTMP / HTTP-FLV / RTSP  ·  自动分段保存 MP4",
            style="Subtitle.TLabel",
        ).pack(anchor=tk.W, pady=(4, 0))

        self.status_badge = tk.Frame(inner, bg=STATUS_READY_BG, padx=12, pady=6)
        self.status_badge.pack(side=tk.RIGHT)
        self.status_dot = tk.Label(
            self.status_badge, text="●", fg=COLOR_READY, bg=STATUS_READY_BG, font=("Segoe UI", 9)
        )
        self.status_dot.pack(side=tk.LEFT)
        self.status_label = tk.Label(
            self.status_badge,
            textvariable=self.status_text,
            fg=COLOR_READY,
            bg=STATUS_READY_BG,
            font=(FONT[0], 9, "bold"),
        )
        self.status_label.pack(side=tk.LEFT, padx=(5, 0))

    def _build_footer(self, parent):
        bar = tk.Frame(parent, bg=THEME_SURFACE, highlightbackground=THEME_BORDER, highlightthickness=1)
        bar.pack(fill=tk.X, side=tk.BOTTOM)

        inner = tk.Frame(bar, bg=THEME_SURFACE, padx=20, pady=12)
        inner.pack(fill=tk.X)

        self.stop_btn = ttk.Button(inner, text="停止录制", command=self._stop_recording, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.RIGHT, padx=(8, 0))
        self.start_btn = ttk.Button(
            inner, text="开始录制", style="Accent.TButton", command=self._start_recording
        )
        self.start_btn.pack(side=tk.RIGHT)

    def _setup_ui(self):
        self._build_header(self.root)

        body = tk.Frame(self.root, bg=THEME_BG, padx=20, pady=16)
        body.pack(fill=tk.BOTH, expand=True)

        # 拉流
        url_card = self._card(body, "拉流地址")
        url_row = ttk.Frame(url_card)
        url_row.pack(fill=tk.X)
        url_entry = ttk.Entry(url_row, textvariable=self.stream_url, font=FONT)
        url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        self._form_widgets.append(url_entry)
        self.test_btn = ttk.Button(url_row, text="测试连接", command=self._test_connection)
        self.test_btn.pack(side=tk.LEFT, padx=(8, 0))
        ttk.Label(url_card, text="rtmp://  ·  http://...flv  ·  rtsp://  ·  Ctrl+Enter 开始", style="Hint.TLabel").pack(
            anchor=tk.W, pady=(8, 0)
        )

        # 分段
        seg_card = self._card(body, "分段设置")
        seg_row = ttk.Frame(seg_card)
        seg_row.pack(fill=tk.X)
        seg_row.columnconfigure(0, weight=1)
        seg_row.columnconfigure(1, weight=1)

        dur_col = ttk.Frame(seg_row)
        dur_col.grid(row=0, column=0, sticky=tk.EW, padx=(0, 8))
        ttk.Label(dur_col, text="每段时长（秒）", style="Hint.TLabel").pack(anchor=tk.W)
        duration_entry = ttk.Entry(dur_col, textvariable=self.segment_duration, font=FONT)
        duration_entry.pack(fill=tk.X, pady=(4, 0), ipady=5)
        self._form_widgets.append(duration_entry)

        cnt_col = ttk.Frame(seg_row)
        cnt_col.grid(row=0, column=1, sticky=tk.EW, padx=(8, 0))
        ttk.Label(cnt_col, text="录制段数", style="Hint.TLabel").pack(anchor=tk.W)
        count_entry = ttk.Entry(cnt_col, textvariable=self.segment_count, font=FONT)
        count_entry.pack(fill=tk.X, pady=(4, 0), ipady=5)
        self._form_widgets.append(count_entry)

        self.segment_hint = ttk.Label(seg_card, text="", style="Info.TLabel")
        self.segment_hint.pack(anchor=tk.W, pady=(10, 0))

        # 保存路径
        path_card = self._card(body, "保存路径")
        path_row = ttk.Frame(path_card)
        path_row.pack(fill=tk.X)

        self.path_entry = ttk.Entry(path_row, textvariable=self.save_path, state="readonly", font=FONT)
        self.path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8), ipady=5)

        self.browse_btn = ttk.Button(path_row, text="浏览…", command=self._browse_path)
        self.browse_btn.pack(side=tk.LEFT)
        self.open_dir_btn = ttk.Button(path_row, text="打开文件夹", command=self._open_save_dir)
        self.open_dir_btn.pack(side=tk.LEFT, padx=(6, 0))

        ttk.Label(path_card, text="选择目录后，录制文件将保存为 output_日期时间_序号.mp4", style="Hint.TLabel").pack(
            anchor=tk.W, pady=(8, 0)
        )

        # 录制进度
        progress_card = self._card(body, "录制进度")
        self.progress_bar = ttk.Progressbar(progress_card, mode="determinate", maximum=100)
        self.progress_bar.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(progress_card, textvariable=self.progress_text, style="Info.TLabel").pack(anchor=tk.W)

        # 日志
        log_card = self._card(body, "运行日志", expand=True)
        log_toolbar = ttk.Frame(log_card)
        log_toolbar.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(log_toolbar, text="Esc 停止录制", style="Hint.TLabel").pack(side=tk.LEFT)
        self.clear_log_btn = ttk.Button(log_toolbar, text="清空日志", command=self._clear_log)
        self.clear_log_btn.pack(side=tk.RIGHT)
        log_frame = tk.Frame(log_card, bg=THEME_FIELD)
        log_frame.pack(fill=tk.BOTH, expand=True)
        log_frame.rowconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)

        self.log_text = tk.Text(
            log_frame,
            height=8,
            state=tk.DISABLED,
            bg=THEME_LOG_BG,
            fg=THEME_TEXT,
            relief=tk.FLAT,
            borderwidth=0,
            font=("Cascadia Mono", 9),
            padx=12,
            pady=10,
            wrap=tk.WORD,
            highlightthickness=1,
            highlightbackground=THEME_BORDER,
            highlightcolor=COLOR_ACCENT,
        )
        self.log_text.grid(row=0, column=0, sticky=tk.NSEW)
        scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        scrollbar.grid(row=0, column=1, sticky=tk.NS)
        self.log_text["yscrollcommand"] = scrollbar.set

        self._build_footer(self.root)

    def _set_status(self, text, recording=False):
        self.status_text.set(text)
        color = COLOR_RECORDING if recording else COLOR_READY
        bg = STATUS_RECORDING_BG if recording else STATUS_READY_BG
        self.status_badge.config(bg=bg)
        self.status_dot.config(fg=color, bg=bg)
        self.status_label.config(fg=color, bg=bg)

    def _update_segment_hint(self):
        try:
            duration = int(self.segment_duration.get().strip())
            count = int(self.segment_count.get().strip())
            if duration <= 0 or count <= 0:
                raise ValueError
            total = duration * count
            self.segment_hint.config(
                text=f"每段 {format_duration(duration)}  ×  {count} 段  ≈  {format_duration(total)}"
            )
        except ValueError:
            self.segment_hint.config(text="请输入有效的分段参数")

    def _set_form_enabled(self, enabled):
        state = tk.NORMAL if enabled else tk.DISABLED
        for widget in self._form_widgets:
            widget.config(state=state)
        self.browse_btn.config(state=state)
        self.open_dir_btn.config(state=state)
        self.test_btn.config(state=state if enabled and not self.is_testing else tk.DISABLED)
        self.path_entry.config(state="readonly" if enabled else tk.DISABLED)

    def _clear_log(self):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _update_recording_progress(self, segment_idx, total_segments, frame_count, segment_frames, fps):
        if segment_frames <= 0:
            return
        percent = min(100, int(frame_count * 100 / segment_frames))
        self.progress_bar["value"] = percent
        elapsed = frame_count / fps if fps > 0 else 0
        total_seg = segment_frames / fps if fps > 0 else 0
        self.progress_text.set(
            f"第 {segment_idx}/{total_segments} 段  ·  "
            f"{format_clock(elapsed)} / {format_clock(total_seg)}  ·  {percent}%"
        )
        self._set_status(f"录制中 {segment_idx}/{total_segments}", recording=True)

    def _reset_progress(self):
        self.progress_bar["value"] = 0
        self.progress_text.set("尚未开始录制")

    def _test_connection(self):
        if self.is_recording or self.is_testing:
            return
        url = self.stream_url.get().strip()
        if not url:
            messagebox.showerror("错误", "请输入拉流地址")
            return
        if not is_valid_stream_url(url):
            messagebox.showerror("错误", "地址应以 rtmp://、http://、https:// 或 rtsp:// 开头")
            return

        self.is_testing = True
        self.test_btn.config(state=tk.DISABLED)
        self._log("正在测试连接…")
        threading.Thread(target=self._test_connection_worker, args=(url,), daemon=True).start()

    def _test_connection_worker(self, url):
        try:
            ok, message = probe_stream(url)
        except Exception as e:
            ok, message = False, f"测试失败: {e}"

        def finish():
            self.is_testing = False
            if not self.is_recording:
                self.test_btn.config(state=tk.NORMAL)
            self._log(message if ok else f"连接失败：{message}")

        self.root.after(0, finish)

    def _log(self, message):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{timestamp}] ", "ts")
        self.log_text.insert(tk.END, f"{message}\n")
        self.log_text.tag_config("ts", foreground=COLOR_HINT)
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _browse_path(self):
        initial = self.save_path.get().strip() or os.path.expanduser("~")
        path = filedialog.askdirectory(initialdir=initial, title="选择视频保存目录")
        if path:
            self.save_path.set(path)
            self._log(f"保存目录: {path}")

    def _open_save_dir(self):
        path = self.save_path.get().strip()
        if not path:
            messagebox.showinfo("提示", "请先选择保存目录")
            return
        if not os.path.isdir(path):
            messagebox.showerror("错误", "目录不存在")
            return
        os.startfile(path)

    def _pick_save_dir(self):
        self._browse_path()
        return bool(self.save_path.get().strip())

    def _start_recording(self):
        if self.is_recording:
            return

        url = self.stream_url.get().strip()
        if not url:
            messagebox.showerror("错误", "请输入拉流地址")
            return
        if not is_valid_stream_url(url):
            messagebox.showerror("错误", "地址应以 rtmp://、http://、https:// 或 rtsp:// 开头")
            return

        save_dir = self.save_path.get().strip()
        if not save_dir:
            if not self._pick_save_dir():
                messagebox.showinfo("提示", "请选择视频保存目录")
                return
            save_dir = self.save_path.get().strip()

        try:
            duration = int(self.segment_duration.get())
            count = int(self.segment_count.get())
            if duration <= 0 or count <= 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("错误", "分段时长和个数必须是大于 0 的整数")
            return

        self._save_config()
        os.makedirs(save_dir, exist_ok=True)

        self.is_recording = True
        self.stop_event.clear()
        self._set_form_enabled(False)
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.progress_bar["value"] = 0
        self.progress_text.set("正在连接流…")
        self._set_status("连接中", recording=True)

        self.recording_thread = threading.Thread(
            target=self._recording_loop, args=(duration, count), daemon=True
        )
        self.recording_thread.start()
        self._log("录制已开始…")

    def _stop_recording(self):
        if not self.is_recording:
            return
        self.stop_event.set()
        self.stop_btn.config(state=tk.DISABLED)
        self._set_status("正在停止…", recording=True)
        self._log("正在停止录制…")

    def _finish_recording(self):
        self.is_recording = False
        self._set_form_enabled(True)
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self._reset_progress()
        self._set_status("就绪", recording=False)
        self._save_config()

    def _log_segment_complete(self, segment_idx, filename):
        if os.path.isfile(filename):
            size_mb = os.path.getsize(filename) / (1024 * 1024)
            self._log(f"第 {segment_idx} 段已完成: {os.path.basename(filename)} ({size_mb:.1f} MB)")
        else:
            self._log(f"第 {segment_idx} 段已完成: {os.path.basename(filename)}")

    def _recording_loop(self, segment_seconds, total_segments):
        url = self.stream_url.get().strip()
        save_dir = self.save_path.get().strip()

        cap = open_stream_capture(url)
        if not cap.isOpened():
            self.root.after(0, lambda: self._log("无法打开拉流地址，请检查网络或地址是否正确"))
            self.root.after(0, self._finish_recording)
            return

        fps = cap.get(cv2.CAP_PROP_FPS)
        if fps <= 0:
            fps = 25

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        self.root.after(0, lambda: self._log(f"流连接成功: {width}x{height} @ {fps:.0f}fps"))

        segment_frames = max(1, int(fps * segment_seconds))
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")

        segment_idx = 1
        frame_count = 0
        writer = None
        current_filename = None
        was_disconnected = False
        reconnect_delay = RECONNECT_BASE_DELAY
        last_progress_at = 0.0

        def create_writer(idx):
            filename = os.path.join(
                save_dir, f"output_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{idx:04d}.mp4"
            )
            self.root.after(
                0, lambda i=idx, f=filename: self._log(f"正在创建第 {i} 个视频: {os.path.basename(f)}")
            )
            return filename, cv2.VideoWriter(filename, fourcc, fps, (width, height))

        current_filename, writer = create_writer(segment_idx)

        try:
            while not self.stop_event.is_set():
                if segment_idx > total_segments:
                    self.root.after(0, lambda: self._log(f"已达到预定录制个数: {total_segments}"))
                    break

                ret, frame = cap.read()
                if not ret:
                    if not was_disconnected:
                        was_disconnected = True
                        self.root.after(0, lambda: self._log("流中断，正在尝试重连…"))
                    time.sleep(reconnect_delay)
                    reconnect_delay = min(reconnect_delay * 2, RECONNECT_MAX_DELAY)
                    cap.release()
                    cap = open_stream_capture(url)
                    if cap.isOpened():
                        ret_retry, frame_retry = cap.read()
                        if ret_retry:
                            was_disconnected = False
                            reconnect_delay = RECONNECT_BASE_DELAY
                            self.root.after(0, lambda: self._log("重连成功，继续录制"))
                            ret, frame = ret_retry, frame_retry
                        else:
                            continue
                    else:
                        continue
                elif was_disconnected:
                    was_disconnected = False
                    reconnect_delay = RECONNECT_BASE_DELAY

                if not ret:
                    continue

                writer.write(frame)
                frame_count += 1

                now = time.monotonic()
                if now - last_progress_at >= PROGRESS_UPDATE_INTERVAL:
                    last_progress_at = now
                    self.root.after(
                        0,
                        lambda s=segment_idx, f=frame_count: self._update_recording_progress(
                            s, total_segments, f, segment_frames, fps
                        ),
                    )

                if frame_count >= segment_frames:
                    writer.release()
                    finished_idx = segment_idx
                    finished_file = current_filename
                    self.root.after(
                        0,
                        lambda i=finished_idx, f=finished_file: self._log_segment_complete(i, f),
                    )
                    segment_idx += 1
                    if segment_idx <= total_segments:
                        current_filename, writer = create_writer(segment_idx)
                        frame_count = 0
                        last_progress_at = 0.0
                    else:
                        writer = None
                        break
        except Exception as e:
            self.root.after(0, lambda ex=e: self._log(f"录制发生错误: {ex}"))
        finally:
            if writer:
                writer.release()
                if current_filename and frame_count > 0:
                    finished_idx = segment_idx
                    finished_file = current_filename
                    self.root.after(
                        0,
                        lambda i=finished_idx, f=finished_file: self._log_segment_complete(i, f),
                    )
            cap.release()
            self.root.after(0, lambda: self._log("录制已停止。"))
            self.root.after(0, self._finish_recording)


if __name__ == "__main__":
    enable_windows_dpi_awareness()
    root = tk.Tk()
    apply_tk_scaling(root)
    StreamRecorderApp(root)
    root.mainloop()
