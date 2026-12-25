"""
Brake Unbal Monitor
- ค้นหา window ชื่อ "Brakes" อัตโนมัติ (รองรับ DPI Scaling และหลายจอ)
- อ่านตัวเลข 7-Segment (Cyan/Green/White) ได้ในตัว ไม่ต้องพึ่ง Tesseract
- มีโหมด Preview ภาพที่แคปและ mask เพื่อตรวจสอบความถูกต้องบนเครื่องจริง
- แสดง Unbal% แบบ Always on Top + Save/Load config จาก config.json
"""

import base64
import ctypes
import io
import json
import os
import re
import sys
import time
import tkinter as tk
from tkinter import messagebox

# ── DPI Awareness (ต้องเรียกก่อนสร้าง Tk window) ────────────────────────────
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-Monitor DPI Aware
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

try:
    from PIL import Image, ImageEnhance, ImageGrab, ImageTk
    import win32gui
    HAS_DEPS = True
except ImportError:
    HAS_DEPS = False

try:
    import pytesseract
    HAS_PYTESSERACT = True
except ImportError:
    HAS_PYTESSERACT = False

# ── Config ───────────────────────────────────────────────────────────────────
TARGET_WINDOW_TITLE = "Brakes"
APP_TITLE = "Brake Unbal & Eff"
PASS_THRESHOLD = 25.00
SERVICE_EFF_PASS = 50.00
HANDBRAKE_EFF_PASS = 20.00
STAGE_FRONT = "front"
STAGE_REAR = "rear"
STAGE_HANDBRAKE = "handbrake"
STAGE_CONFIRM_FRAMES = 2
MIN_VALID_WEIGHT = 10.0
SCAN_INTERVAL_MS = 350   # อ่านค่าเร็วขึ้น (~3 ครั้ง/วินาที) เพราะ 7-segment decoder ทำงานใน <5ms
CONFIG_FILE = os.path.join(
    os.path.dirname(sys.executable if getattr(sys, "frozen", False) else __file__),
    "config.json",
)

# Tesseract path (optional fallback สำหรับฟอนต์ทั่วไปที่ไม่ใช่ 7-segment)
TESS_PATH = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ── Colors ───────────────────────────────────────────────────────────────────
BG     = "#0d0d0d"
GREEN  = "#00ff41"
RED    = "#ff4444"
YELLOW = "#ffd700"
CYAN   = "#20d8c8"
GRAY   = "#888888"
PANEL  = "#1a1a1a"

# ── 7-Segment Lookup Table: (a, b, c, d, e, f, g) ────────────────────────────
SEG_TABLE = {
    (1, 1, 1, 1, 1, 1, 0): "0",
    (0, 1, 1, 0, 0, 0, 0): "1",
    (0, 0, 0, 0, 1, 1, 0): "1",
    (1, 1, 0, 1, 1, 0, 1): "2",
    (1, 1, 1, 1, 0, 0, 1): "3",
    (0, 1, 1, 0, 0, 1, 1): "4",
    (1, 0, 1, 1, 0, 1, 1): "5",
    (1, 0, 1, 1, 1, 1, 1): "6",
    (0, 0, 1, 1, 1, 1, 1): "6",
    (1, 1, 1, 0, 0, 0, 0): "7",
    (1, 1, 1, 0, 0, 1, 0): "7",
    (1, 1, 1, 1, 1, 1, 1): "8",
    (1, 1, 1, 1, 0, 1, 1): "9",
    (1, 1, 1, 0, 0, 1, 1): "9",
}


# ── Embedded Brake Icons (42x42 PNG alpha masks, aspect-ratio preserved) ─────
FOOT_BRAKE_ICON_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAADYAAAAqCAAAAADdOvfhAAADJ0lEQVR42s2WTWhdRRiG35m5"
    "1zTRWzCEShtCqalY0IVSVGwWbVEJ+FOyEamLCAX/umgMLbSLolRBiT9YNe0iKJRgNkajtFQb"
    "V6IhNBa0C/+K0kQU1Jo2jY1NPWdmHhe5N/eYnODNSr/VMHNe3u/75v3eOdL/L4xtODtUUmGZ"
    "MKceOHWj3LJQVremwfN7h6xdToqFMQIeXtAyCJ124YEQ+WBVzQVac8MfIQKQcuYOFUxtZGYI"
    "z1x4Lj8m2ZpS3D6PggCHG2rph2kaj2EeRvSMbPh3WEG78BkYpEzUwramD9JIJs+u7Llzzi0u"
    "1lqVtp6mWp7nROarcletc9Zk5CFp8+SBlufSCmEMV1qzqOIDPXu2rq1yGCtJhdbrn4cf2jd8"
    "XCb07K8qxZimUYALI8/etb6+slt3W7F9evrFnV/DkXWPTuEDga8K1XSs+km89wAXvx9wTw24"
    "jk+uvSfe1xzh5I6DgcnHW96ENEnaMmRqvJR4IHrv4XONRO2lcROHdD6mJL1Pfgofbrz/LLyR"
    "FaUtDBLKzQrh3KsXZjqG/MtvxUtfBAjwbffT56BrZe97jcZkO1J6PeAj+eGhv/N9dudd7O2j"
    "lduJaSREvKciqxiYOvCgbPZ2JKMVPd3S7hlCWJpw+CpjFqj8ERhr07pBSJfApeFLZxZO4i1n"
    "4PJrDXp4AnIJY/CbFjmCUdPhBMa3q3QwXaD4iu6P5Yynke4+BQyu1ebTENKwqLZOk2MjpqgV"
    "O6dheq+050fgn9cRmWqUyZv97tH1LceBsTu1srP/uwU5xrfzvM6aNecJ+/TQOKR9Jenqm565"
    "GGNmNrflWZ3TUWY5Lq06FOGbtoKkJ0JSrexknc23pyT8cp0pSls+g2G5ottYnemULTk5WrN6"
    "MiR0ysk4FfaN3CsrU9w/W+5Lwkt5lTkd4S+OzmWfOb/5I0gjCcecMzmobeGKn2md8wEZV144"
    "acdvEBmuN2aRNTm3+legS0W7IApOzX2z9NZZZ63NqH9uVWqfdcmJJZyyuTiRI6p3JaV/Gqlk"
    "8t+bGa5RlBTqB96xsbJP7fHKfLsK+qnW19E3/Pwf/XH8DRaj1Gl2VYl2AAAAAElFTkSuQmCC"
)
HAND_BRAKE_ICON_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAACoAAAAqCAAAAADgqJaHAAACfUlEQVR42qWUTUhUURTH/+e+"
    "5weWYiU1LtSlMaUQSoSVLRqiBImEtkFFULguaBlRFLQoLISkWhqMZl9UizZZhJm0CFpELjIR"
    "K1QKdL7effffYpx5H76Zgs7mweX3/uf8z7nnApGh8h+xfWcCALDPrhMpnlHuf7Q1IJZGTUss"
    "1vLpiTIFDes5A7HYgQplA1uufCPJKVhFacEwU04xslzoAFB77jtpspoXlFeIiEoy56lqLh5r"
    "PzNNak3+umR7qoAKsSb/hzFcPN+AV/1+NqxrNLVL17yLdz3r28tThZ4AgFIqSSfojpo9m0jd"
    "3eHE17C5IGrc37v2u4YHYvXBtksEy5W2BI3p8YuWYF1m2hM0uS6/sYI3HSrXZNoT5HHYodEr"
    "laQb8mYybYduVPkGX6xhwrj+WufSdNOdvitUCGObFzDexdG407YileP7REXcvs5Ad51cb+uy"
    "4QesRWFhqNAFw68/qdnbusSboQbku2BVPM2zJsvB+llmeWTzQQVBFItHq7oO+zfOMsvDUekB"
    "CBLVI8wZTn9mlv0NM3TnbIncKnWCo3jINEes90zxZNMX3otWtfGSfIAxZnitYpImJRv2RFdq"
    "oblunBzFKNO8uP4Nb1vROw0b8YUheUsmK8dIU2NtA5QlkeT2eXJQvSYvI7k8EAl5pHZ4q25y"
    "qknQCIgqR5IZHq2qhQj+oknmeL0aEPyddDgAkZKYj9QcgFUO9JHD/0ga86O+lOsgSYdXw/sW"
    "nuYqSc2EWGVIhfh8cafjKJNfSWymQBruKIkqQHi3Wa9mdbG1jCsLfd6Oaj4uY0thIpfx3vbs"
    "blglRbuD705qZ4kSbGLpNL3xiKlsBPGf8Qf9Njve1uzIBgAAAABJRU5ErkJggg=="
)


def _hex_to_rgb(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _make_tinted_icon(b64_png, fg_hex, bg_hex=PANEL):
    """สร้าง ImageTk.PhotoImage จาก PNG alpha mask ที่ฝังไว้ พร้อมย้อมสีตามสถานะ"""
    if not HAS_DEPS:
        return None
    try:
        mask = Image.open(io.BytesIO(base64.b64decode(b64_png))).convert("L")
        fg_img = Image.new("RGB", mask.size, _hex_to_rgb(fg_hex))
        bg_img = Image.new("RGB", mask.size, _hex_to_rgb(bg_hex))
        out = Image.composite(fg_img, bg_img, mask)
        return ImageTk.PhotoImage(out)
    except Exception:
        return None


# ── Helpers: Window & Screen ─────────────────────────────────────────────────
def get_virtual_screen_rect():
    """คืน (x, y, width, height) ของพื้นที่หน้าจอทั้งหมด (รองรับหลายจอ)"""
    u32 = ctypes.windll.user32
    vx = u32.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN
    vy = u32.GetSystemMetrics(77)  # SM_YVIRTUALSCREEN
    vw = u32.GetSystemMetrics(78)  # SM_CXVIRTUALSCREEN
    vh = u32.GetSystemMetrics(79)  # SM_CYVIRTUALSCREEN
    return vx, vy, vw, vh


def find_window(title):
    """หา (hwnd, window_title) ของ window ที่ตรงกับ title (เน้นตรงชื่อก่อน)"""
    exact = []
    partial = []
    target_low = title.strip().lower()
    app_low = APP_TITLE.lower()

    def enum_cb(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        t = win32gui.GetWindowText(hwnd).strip()
        if not t:
            return
        t_low = t.lower()
        if t_low == app_low:
            return
        if t_low == target_low:
            exact.append((hwnd, t))
        elif target_low in t_low:
            partial.append((hwnd, t))

    win32gui.EnumWindows(enum_cb, None)
    if exact:
        return exact[0]
    if partial:
        partial.sort(key=lambda item: len(item[1]))
        return partial[0]
    return None, None


def get_window_rect(hwnd):
    """คืน (left, top, right, bottom) ของ window"""
    return win32gui.GetWindowRect(hwnd)


def capture_region(hwnd, rel_rect):
    """
    ถ่ายภาพ region สัมพัทธ์กับ window (รองรับหลายจอ)
    rel_rect = (x1, y1, x2, y2) relative to window top-left
    """
    wx, wy, _, _ = get_window_rect(hwnd)
    abs_rect = (
        int(wx + rel_rect[0]),
        int(wy + rel_rect[1]),
        int(wx + rel_rect[2]),
        int(wy + rel_rect[3]),
    )
    if abs_rect[2] <= abs_rect[0] or abs_rect[3] <= abs_rect[1]:
        raise ValueError("Invalid capture region")
    return ImageGrab.grab(bbox=abs_rect, all_screens=True)


# ── 7-Segment Decoder (Pure Python + Pillow) ─────────────────────────────────
def _otsu_threshold(values):
    hist = [0] * 256
    for v in values:
        hist[v] += 1
    total = len(values)
    if total == 0:
        return 128
    sum_all = sum(i * hist[i] for i in range(256))
    sum_b = 0
    w_b = 0
    max_var = -1.0
    best_t = 128
    for t in range(256):
        w_b += hist[t]
        if w_b == 0:
            continue
        w_f = total - w_b
        if w_f == 0:
            break
        sum_b += t * hist[t]
        m_b = sum_b / w_b
        m_f = (sum_all - sum_b) / w_f
        var_between = w_b * w_f * (m_b - m_f) ** 2
        if var_between > max_var:
            max_var = var_between
            best_t = t
    return best_t


def make_digit_mask(img, cyan_only=False):
    """
    สร้าง binary mask (list[list[int]]) และภาพ mask (PIL.Image 'L')
    รองรับทั้งตัวเลข 7-Segment สีฟ้า/เขียวบนพื้นเข้ม (โปรแกรม Brakes จริง)
    และตัวเลขขาว/เทาบนพื้นเข้มทั่วไป
    """
    rgb = img.convert("RGB")
    w, h = rgb.size
    raw = rgb.tobytes()
    n = w * h
    if n == 0:
        return None, None, "empty"

    rs = raw[0::3]
    gs = raw[1::3]
    bs = raw[2::3]

    # คะแนนสีเขียว/ฟ้า (G - R): แยกตัวเลข Cyan/Green ออกจากทั้งพื้นดำและขอบเทา/ฟ้าอ่อน
    gr_vals = [g - r if g > r else 0 for r, g in zip(rs, gs)]
    sorted_gr = sorted(gr_vals)
    p98_gr = sorted_gr[min(n - 1, int(n * 0.98))]
    p99_gr = sorted_gr[min(n - 1, int(n * 0.99))]

    if p98_gr >= 50:
        t = max(_otsu_threshold(gr_vals), int(p99_gr * 0.55), 50)
        flat = [1 if (gr_vals[i] > t and gs[i] >= 80) else 0 for i in range(n)]
        mode = f"7seg-cyan (t={t})"
    elif cyan_only:
        empty_img = Image.new("L", (w, h), 0)
        return None, empty_img, "no-cyan"
    else:
        # โหมดขาวดำ / สีอื่นบนพื้นเข้ม
        luma = [(77 * r + 150 * g + 29 * b) >> 8 for r, g, b in zip(rs, gs, bs)]
        sorted_luma = sorted(luma)
        p02 = sorted_luma[int(n * 0.02)]
        p98 = sorted_luma[min(n - 1, int(n * 0.98))]
        if p98 - p02 < 35:
            # พื้นเรียบไม่มีตัวเลข
            empty_mask = [[0] * w for _ in range(h)]
            empty_img = Image.new("L", (w, h), 0)
            return empty_mask, empty_img, "blank"
        t = _otsu_threshold(luma)
        bright_count = sum(1 for v in luma if v > t)
        invert = bright_count > n * 0.65
        if invert:
            flat = [1 if v < t else 0 for v in luma]
        else:
            flat = [1 if v > t else 0 for v in luma]
        mode = f"luma (t={t})"

    mask = [flat[y * w:(y + 1) * w] for y in range(h)]
    mask_bytes = bytes(255 if v else 0 for v in flat)
    mask_img = Image.frombytes("L", (w, h), mask_bytes)
    return mask, mask_img, mode


def decode_7seg(img, cyan_only=False):
    """
    อ่านตัวเลข 7-segment จากภาพ
    คืน (float หรือ None, mask_img, debug_text)
    """
    mask, mask_img, mode = make_digit_mask(img, cyan_only=cyan_only)
    if mask is None:
        return None, mask_img, mode

    h = len(mask)
    w = len(mask[0]) if h else 0
    if w < 5 or h < 8:
        return None, mask_img, f"{mode}: too small"

    # 1. หาแถบแนวตั้งหลักของตัวเลข (เชื่อมช่องว่างกลางของเลข 1 ด้วย)
    row_counts = [sum(mask[y]) for y in range(h)]
    max_rc = max(row_counts) if row_counts else 0
    if max_rc == 0:
        return None, mask_img, f"{mode}: empty"

    r_thresh = max(1, int(max_rc * 0.08))
    max_vgap = max(3, int(h * 0.14))
    vbands = []
    in_band = False
    b_start = 0
    vgap = 0
    for y in range(h):
        if row_counts[y] >= r_thresh:
            if not in_band:
                b_start = y
                in_band = True
            vgap = 0
        else:
            if in_band:
                vgap += 1
                if vgap > max_vgap:
                    vbands.append((b_start, y - vgap))
                    in_band = False
    if in_band:
        vbands.append((b_start, h - 1 - vgap))

    if not vbands:
        return None, mask_img, f"{mode}: no vband"

    # เลือกแถบแนวตั้งที่มีจำนวนพิกเซลรวมมากที่สุด
    y1, y2 = max(vbands, key=lambda b: sum(row_counts[b[0]:b[1] + 1]))
    dh = y2 - y1 + 1
    if dh < max(8, int(h * 0.25)):
        return None, mask_img, f"{mode}: dh={dh}"

    # 2. แยกหลักตัวเลขตามแนวนอน (column projection)
    col_counts = [sum(mask[y][x] for y in range(y1, y2 + 1)) for x in range(w)]
    c_thresh = max(1, int(dh * 0.04))
    max_hgap = max(1, int(dh * 0.03))

    runs = []
    in_run = False
    start = 0
    gap = 0
    for x in range(w):
        if col_counts[x] >= c_thresh:
            if not in_run:
                start = x
                in_run = True
            gap = 0
        else:
            if in_run:
                gap += 1
                if gap > max_hgap:
                    runs.append((start, x - gap))
                    in_run = False
    if in_run:
        runs.append((start, w - 1 - gap))

    # กรอง noise และแยกหลักที่ติดกัน (ถ้ากว้างเกิน 0.95 * dh)
    clean_runs = []
    for rx1, rx2 in runs:
        rw = rx2 - rx1 + 1
        if rw < max(2, int(dh * 0.08)):
            continue
        run_ys = [y for y in range(y1, y2 + 1) if any(mask[y][rx1:rx2 + 1])]
        if not run_ys:
            continue
        run_h = run_ys[-1] - run_ys[0] + 1
        if run_h < dh * 0.55:
            continue
        if rw > dh * 1.05:
            mid_lo = rx1 + int(rw * 0.30)
            mid_hi = rx1 + int(rw * 0.70)
            split_x = min(range(mid_lo, mid_hi + 1), key=lambda x: col_counts[x])
            if col_counts[split_x] <= max(2, int(dh * 0.12)):
                if split_x - 1 > rx1:
                    clean_runs.append((rx1, split_x - 1))
                if rx2 > split_x + 1:
                    clean_runs.append((split_x + 1, rx2))
                continue
        clean_runs.append((rx1, rx2))

    if not clean_runs:
        return None, mask_img, f"{mode}: no digits"

    # 3. ตรวจ 7 segments ของแต่ละหลัก
    def zone_fill(bx1, by1, bx2, by2, fx1, fy1, fx2, fy2):
        bw = bx2 - bx1 + 1
        bh = by2 - by1 + 1
        zx1 = max(bx1, min(bx2, bx1 + int(bw * fx1)))
        zx2 = max(bx1, min(bx2, bx1 + max(int(bw * fx2), int(bw * fx1) + 1)))
        zy1 = max(by1, min(by2, by1 + int(bh * fy1)))
        zy2 = max(by1, min(by2, by1 + max(int(bh * fy2), int(bh * fy1) + 1)))
        total = (zy2 - zy1 + 1) * (zx2 - zx1 + 1)
        if total <= 0:
            return 0.0
        lit = 0
        for yy in range(zy1, zy2 + 1):
            row = mask[yy]
            for xx in range(zx1, zx2 + 1):
                lit += row[xx]
        return lit / total

    digits = []
    for rx1, rx2 in clean_runs:
        rw = rx2 - rx1 + 1
        if rw > dh * 1.15:
            return None, mask_img, f"{mode}: wide run"
        ratio = rw / dh
        if ratio < 0.36:
            top_f = zone_fill(rx1, y1, rx2, y2, 0.0, 0.15, 1.0, 0.45)
            bot_f = zone_fill(rx1, y1, rx2, y2, 0.0, 0.55, 1.0, 0.85)
            if top_f > 0.25 and bot_f > 0.25:
                digits.append("1")
                continue

        scores = (
            zone_fill(rx1, y1, rx2, y2, 0.28, 0.00, 0.72, 0.22),  # a (top)
            zone_fill(rx1, y1, rx2, y2, 0.68, 0.18, 1.00, 0.45),  # b (top-right)
            zone_fill(rx1, y1, rx2, y2, 0.68, 0.55, 1.00, 0.82),  # c (bot-right)
            zone_fill(rx1, y1, rx2, y2, 0.28, 0.78, 0.72, 1.00),  # d (bottom)
            zone_fill(rx1, y1, rx2, y2, 0.00, 0.55, 0.32, 0.82),  # e (bot-left)
            zone_fill(rx1, y1, rx2, y2, 0.00, 0.18, 0.32, 0.45),  # f (top-left)
            zone_fill(rx1, y1, rx2, y2, 0.28, 0.40, 0.72, 0.60),  # g (middle)
        )
        bits = tuple(1 if s >= 0.28 else 0 for s in scores)
        if bits == (1, 1, 1, 1, 1, 1, 1):
            top_hole = zone_fill(rx1, y1, rx2, y2, 0.34, 0.22, 0.66, 0.40)
            bot_hole = zone_fill(rx1, y1, rx2, y2, 0.34, 0.60, 0.66, 0.78)
            if top_hole > 0.75 and bot_hole > 0.75:
                return None, mask_img, f"{mode}: solid block"
        ch = SEG_TABLE.get(bits)
        if ch is None:
            return None, mask_img, f"{mode}: unknown seg"
        digits.append(ch)

    text = "".join(digits)
    return float(text), mask_img, f"7seg: {text}"


def ocr_fallback(img):
    """Fallback ด้วย Tesseract (เฉพาะกรณีฟอนต์ธรรมดาและเครื่องมี Tesseract)"""
    if not HAS_PYTESSERACT or not os.path.exists(TESS_PATH):
        return None
    try:
        pytesseract.pytesseract.tesseract_cmd = TESS_PATH
        g = img.resize((img.width * 3, img.height * 3), Image.LANCZOS).convert("L")
        g = ImageEnhance.Contrast(g).enhance(3.0)
        # แปลงเป็นตัวอักษรดำบนพื้นขาว + ขอบขาว เพื่อให้ Tesseract อ่านแม่นขึ้น
        bin_img = g.point(lambda p: 0 if p > 110 else 255)
        padded = Image.new("L", (bin_img.width + 20, bin_img.height + 20), 255)
        padded.paste(bin_img, (10, 10))
        cfg = "--psm 7 -c tessedit_char_whitelist=0123456789"
        text = pytesseract.image_to_string(padded, config=cfg).strip()
        nums = re.findall(r"\d+", text)
        if nums:
            return float(nums[0])
    except Exception:
        pass
    return None


def read_number(img, cyan_only=False):
    """อ่านตัวเลขจากภาพ: ใช้ 7-segment decoder ก่อน แล้วค่อย fallback Tesseract"""
    val, mask_img, info = decode_7seg(img, cyan_only=cyan_only)
    if val is not None:
        return val, mask_img, info
    if not cyan_only:
        fb = ocr_fallback(img)
        if fb is not None:
            return fb, mask_img, f"ocr: {int(fb)}"
    return None, mask_img, info


def detect_car_stage(img):
    """
    ตรวจจับขั้นตอนการทดสอบจากมาร์กสามเหลี่ยมสีเหลืองบนรูปรถด้านขวา
    (หน้า = เพลาหน้า, หลัง = เพลาหลัง, กลาง+หลัง หรือ กลาง+ล้อล็อก = เบรกมือ)
    คืน (stage หรือ None, mask_img, info_text)
    """
    rgb = img.convert("RGB")
    w, h = rgb.size
    if w == 0 or h == 0:
        return None, None, "empty"

    raw = rgb.tobytes()
    green_ys = []
    yellow_ys = []
    mask_buf = bytearray(w * h * 3)

    idx = 0
    for y in range(h):
        for x in range(w):
            r = raw[idx]
            g = raw[idx + 1]
            b = raw[idx + 2]
            if r >= 140 and g >= 130 and (min(r, g) - b) >= 60 and abs(r - g) <= 75:
                yellow_ys.append(y)
                mask_buf[idx] = 255
                mask_buf[idx + 1] = 215
                mask_buf[idx + 2] = 0
            elif g >= 90 and (g - r) >= 30 and (g - b) >= 15:
                green_ys.append(y)
                mask_buf[idx] = 24
                mask_buf[idx + 1] = 68
                mask_buf[idx + 2] = 24
            idx += 3

    mask_img = Image.frombytes("RGB", (w, h), bytes(mask_buf))

    if len(green_ys) >= 30:
        green_ys.sort()
        gy1 = green_ys[int(len(green_ys) * 0.02)]
        gy2 = green_ys[min(len(green_ys) - 1, int(len(green_ys) * 0.98))]
        if gy2 - gy1 < 20:
            gy1, gy2 = 0, h - 1
    else:
        gy1, gy2 = 0, h - 1

    gh = max(1, gy2 - gy1)
    top_cnt = mid_cnt = bot_cnt = 0
    for y in yellow_ys:
        ny = (y - gy1) / gh
        if ny < 0.36:
            top_cnt += 1
        elif ny < 0.66:
            mid_cnt += 1
        else:
            bot_cnt += 1

    min_px = max(8, int(gh * gh * 0.0015))
    if mid_cnt >= min_px:
        stage = STAGE_HANDBRAKE
    elif top_cnt >= min_px and top_cnt > bot_cnt:
        stage = STAGE_FRONT
    elif bot_cnt >= min_px and bot_cnt > top_cnt:
        stage = STAGE_REAR
    else:
        stage = None

    return stage, mask_img, f"{stage or 'none'} (T={top_cnt} M={mid_cnt} B={bot_cnt})"


def calc_unbal(lf, rf):
    if lf is None or rf is None:
        return None
    mx = max(lf, rf)
    mn = min(lf, rf)
    if mx == 0:
        return None
    return (mx - mn) / mx * 100


def calc_efficiency(force_total, weight_total):
    if force_total is None or weight_total is None or weight_total <= 0:
        return None
    return (force_total / weight_total) * 100.0


class BrakeSession:
    """เก็บสถานะการทดสอบรถ 1 คัน (2 เพลา + เบรกมือ) และคำนวณประสิทธิภาพแบบเรียลไทม์"""

    def __init__(self):
        self._ever_saw_marker = False
        self.reset()

    def reset(self):
        self.stage = STAGE_FRONT
        self.w1 = None
        self.w2 = None
        self.lf1 = None
        self.rf1 = None
        self.lf2 = None
        self.rf2 = None
        self.lf_hb = None
        self.rf_hb = None
        self._pending_stage = None
        self._pending_count = 0
        self._manual_ignore_marker = None
        self._hb_wait_change = False

    def set_manual_stage(self, stage, current_marker=None):
        self.stage = stage
        self._pending_stage = None
        self._pending_count = 0
        self._manual_ignore_marker = current_marker
        self._hb_wait_change = False

    def update(self, lf, rf, weight, marker):
        # 1. Stage tracking from car marker (ignore None frames for blink tolerance)
        if marker is not None:
            self._ever_saw_marker = True
            skip_marker = False
            if self._manual_ignore_marker is not None:
                if marker == self._manual_ignore_marker:
                    skip_marker = True
                else:
                    self._manual_ignore_marker = None

            if not skip_marker:
                if marker != self.stage:
                    if marker == self._pending_stage:
                        self._pending_count += 1
                    else:
                        self._pending_stage = marker
                        self._pending_count = 1

                    if self._pending_count >= STAGE_CONFIRM_FRAMES:
                        prev = self.stage
                        if marker == STAGE_FRONT and prev in (STAGE_REAR, STAGE_HANDBRAKE):
                            self.reset()
                        else:
                            self.stage = marker
                            if (
                                marker == STAGE_HANDBRAKE
                                and prev == STAGE_REAR
                                and self.lf2 is not None
                                and self.rf2 is not None
                            ):
                                self._hb_wait_change = True
                        self._pending_stage = None
                        self._pending_count = 0
                else:
                    self._pending_stage = None
                    self._pending_count = 0

        stage_transition_pending = (
            marker is not None
            and marker != self.stage
            and marker != self._manual_ignore_marker
        )

        # 2. Weight recording
        if not stage_transition_pending and weight is not None and weight >= MIN_VALID_WEIGHT:
            if self.stage == STAGE_FRONT:
                front_braked = (
                    self.lf1 is not None
                    and self.rf1 is not None
                    and (self.lf1 + self.rf1) > 0
                )
                if not (
                    self.w1 is not None
                    and front_braked
                    and marker is None
                    and self._ever_saw_marker
                ):
                    self.w1 = weight
            elif self.stage == STAGE_REAR:
                self.w2 = weight

        # 3. Force recording
        if not stage_transition_pending:
            if lf is not None and rf is not None:
                if self.stage == STAGE_FRONT:
                    if (lf + rf > 0) or (self.lf1 is None and self.rf1 is None):
                        self.lf1, self.rf1 = lf, rf
                elif self.stage == STAGE_REAR:
                    if (lf + rf > 0) or (self.lf2 is None and self.rf2 is None):
                        self.lf2, self.rf2 = lf, rf
                elif self.stage == STAGE_HANDBRAKE:
                    if self._hb_wait_change:
                        if (lf == 0 and rf == 0) or (lf != self.lf2 or rf != self.rf2):
                            self._hb_wait_change = False
                    if not self._hb_wait_change:
                        if (lf + rf > 0) or (self.lf_hb is None and self.rf_hb is None):
                            self.lf_hb, self.rf_hb = lf, rf
            else:
                if self.stage == STAGE_HANDBRAKE and self._hb_wait_change:
                    self._hb_wait_change = False

        # 4. Compute metrics
        unbal = calc_unbal(lf, rf)
        total_weight = (
            (self.w1 + self.w2)
            if (self.w1 is not None and self.w2 is not None)
            else None
        )

        if stage_transition_pending:
            axle_eff = None
        elif self.stage == STAGE_FRONT:
            axle_eff = (
                calc_efficiency(lf + rf, self.w1)
                if (lf is not None and rf is not None)
                else None
            )
        elif self.stage == STAGE_REAR:
            axle_eff = (
                calc_efficiency(lf + rf, self.w2)
                if (lf is not None and rf is not None)
                else None
            )
        else:
            axle_eff = (
                calc_efficiency(lf + rf, total_weight)
                if (not self._hb_wait_change and lf is not None and rf is not None)
                else None
            )

        if (
            self.w1 is not None
            and self.w2 is not None
            and self.lf1 is not None
            and self.rf1 is not None
        ):
            if (
                self.stage == STAGE_REAR
                and not stage_transition_pending
                and lf is not None
                and rf is not None
            ):
                f2 = lf + rf
            elif self.lf2 is not None and self.rf2 is not None:
                f2 = self.lf2 + self.rf2
            else:
                f2 = None
            service_eff = (
                calc_efficiency(self.lf1 + self.rf1 + f2, total_weight)
                if f2 is not None
                else None
            )
        else:
            service_eff = None

        if total_weight is not None:
            if (
                self.stage == STAGE_HANDBRAKE
                and not stage_transition_pending
                and not self._hb_wait_change
                and lf is not None
                and rf is not None
            ):
                f_hb = lf + rf
            elif self.lf_hb is not None and self.rf_hb is not None:
                f_hb = self.lf_hb + self.rf_hb
            else:
                f_hb = None
            handbrake_eff = (
                calc_efficiency(f_hb, total_weight) if f_hb is not None else None
            )
        else:
            handbrake_eff = None

        return {
            "stage": self.stage,
            "unbal": unbal,
            "axle_eff": axle_eff,
            "service_eff": service_eff,
            "handbrake_eff": handbrake_eff,
            "w1": self.w1,
            "w2": self.w2,
            "total_weight": total_weight,
            "lf1": self.lf1,
            "rf1": self.rf1,
            "lf2": self.lf2,
            "rf2": self.rf2,
            "lf_hb": self.lf_hb,
            "rf_hb": self.rf_hb,
        }


def load_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_config(data):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# ── Region Selector ──────────────────────────────────────────────────────────
class RegionSelector:
    """overlay เต็มพื้นที่ทุกหน้าจอให้ลากกรอบเลือก region"""

    def __init__(self, root, title, callback, on_cancel=None):
        self.callback = callback
        self.on_cancel = on_cancel
        self.start_x = self.start_y = 0
        self.rect_id = None

        vx, vy, vw, vh = get_virtual_screen_rect()
        self.vx = vx
        self.vy = vy

        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.geometry(f"{vw}x{vh}+{vx}+{vy}")
        self.win.attributes("-alpha", 0.3)
        self.win.attributes("-topmost", True)
        self.win.configure(bg="black")
        self.win.title(title)

        self.canvas = tk.Canvas(
            self.win, cursor="cross", bg="black", highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)

        lbl = tk.Label(
            self.win,
            text=f"ลากกรอบครอบตัวเลข  {title}  แล้วปล่อย  (กด Esc เพื่อยกเลิก)",
            font=("Tahoma", 16, "bold"),
            bg="black",
            fg="#00ff41",
        )
        lbl.place(relx=0.5, rely=0.05, anchor="center")

        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.win.bind("<Escape>", self._cancel)
        self.win.focus_force()

    def _cancel(self, _e=None):
        self.win.destroy()
        if self.on_cancel:
            self.on_cancel()

    def on_press(self, e):
        self.start_x, self.start_y = e.x_root, e.y_root
        if self.rect_id:
            self.canvas.delete(self.rect_id)

    def on_drag(self, e):
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        cx = e.x_root - self.vx
        cy = e.y_root - self.vy
        sx = self.start_x - self.vx
        sy = self.start_y - self.vy
        self.rect_id = self.canvas.create_rectangle(
            sx, sy, cx, cy, outline="#00ff41", width=2
        )

    def on_release(self, e):
        x1, y1 = min(self.start_x, e.x_root), min(self.start_y, e.y_root)
        x2, y2 = max(self.start_x, e.x_root), max(self.start_y, e.y_root)
        self.win.destroy()
        if x2 - x1 < 8 or y2 - y1 < 8:
            if self.on_cancel:
                self.on_cancel()
            return
        self.callback((x1, y1, x2, y2))


# ── Main App ─────────────────────────────────────────────────────────────────
class BrakeUnbalApp:
    THUMB_W = 128
    THUMB_H = 50
    UI_FONT = "Tahoma"

    def __init__(self, root):
        self.root = root
        self.config = load_config()
        self.lf_region = self.config.get("lf_region")
        self.rf_region = self.config.get("rf_region")
        self.weight_region = self.config.get("weight_region")
        self.car_region = self.config.get("car_region")
        self.session = BrakeSession()
        self._last_marker = None
        self.show_preview = False
        self._preview_refs = []
        self._blank_thumb = tk.PhotoImage(width=self.THUMB_W, height=self.THUMB_H)
        self._foot_icons = {
            "idle": _make_tinted_icon(FOOT_BRAKE_ICON_B64, "#666666", PANEL),
            "pass": _make_tinted_icon(FOOT_BRAKE_ICON_B64, "#00d838", PANEL),
            "fail": _make_tinted_icon(FOOT_BRAKE_ICON_B64, RED, PANEL),
        }
        self._hand_icons = {
            "idle": _make_tinted_icon(HAND_BRAKE_ICON_B64, "#666666", PANEL),
            "pass": _make_tinted_icon(HAND_BRAKE_ICON_B64, "#00d838", PANEL),
            "fail": _make_tinted_icon(HAND_BRAKE_ICON_B64, RED, PANEL),
        }
        self._build_ui()
        self._start_scan()

    def _fit_window(self):
        self.root.update_idletasks()
        req_w = max(325, self.root.winfo_reqwidth())
        req_h = self.root.winfo_reqheight()
        self.root.geometry(f"{req_w}x{req_h}")

    # ── UI ───────────────────────────────────────────────────────────────────
    def _build_ui(self):
        r = self.root
        r.title(APP_TITLE)
        r.resizable(False, False)
        r.attributes("-topmost", True)
        r.configure(bg=BG)

        # Header bar
        bar = tk.Frame(r, bg="#111111", height=28)
        bar.pack(fill="x")
        tk.Label(
            bar,
            text="🔧 Brake Unbal & Eff",
            font=(self.UI_FONT, 9, "bold"),
            bg="#111111",
            fg=YELLOW,
        ).pack(side="left", padx=10, pady=4)

        # Status
        self.status_var = tk.StringVar(value="กำลังหา Brakes window...")
        tk.Label(
            r,
            textvariable=self.status_var,
            font=(self.UI_FONT, 8),
            bg=BG,
            fg=GRAY,
            wraplength=295,
        ).pack(pady=(6, 2), padx=8)

        # Stage bar + Reset button
        stage_row = tk.Frame(r, bg=BG)
        stage_row.pack(pady=(2, 4), padx=10, fill="x")
        self._stage_btns = {}
        for st, text in [
            (STAGE_FRONT, "1 หน้า"),
            (STAGE_REAR, "2 หลัง"),
            (STAGE_HANDBRAKE, "3 เบรกมือ"),
        ]:
            btn = tk.Button(
                stage_row,
                text=text,
                font=(self.UI_FONT, 8, "bold"),
                bg="#222222",
                fg=GRAY,
                relief="flat",
                padx=7,
                pady=2,
                cursor="hand2",
                command=lambda s=st: self._on_manual_stage(s),
            )
            btn.pack(side="left", padx=2)
            self._stage_btns[st] = btn

        tk.Button(
            stage_row,
            text="↺ ใหม่",
            font=(self.UI_FONT, 8, "bold"),
            bg="#2e1a1a",
            fg="#ffaaaa",
            relief="flat",
            padx=7,
            pady=2,
            cursor="hand2",
            command=self._reset_session,
        ).pack(side="right", padx=2)

        # LF / RF + Axle 1 / Axle 2 Weight cards (2x2 grid)
        cards = tk.Frame(r, bg=BG)
        cards.pack(fill="x", pady=(2, 4), padx=10)
        cards.columnconfigure(0, weight=1, uniform="cards")
        cards.columnconfigure(1, weight=1, uniform="cards")

        self._lf_val = tk.StringVar(value="---")
        self._rf_val = tk.StringVar(value="---")
        self._w1_val = tk.StringVar(value="---")
        self._w2_val = tk.StringVar(value="---")

        for col_idx, (label, var) in enumerate([("LF", self._lf_val), ("RF", self._rf_val)]):
            col = tk.Frame(
                cards,
                bg=PANEL,
                bd=0,
                highlightbackground="#333",
                highlightthickness=1,
            )
            col.grid(row=0, column=col_idx, sticky="ew", padx=3, pady=(0, 4))
            tk.Label(
                col, text=label, font=(self.UI_FONT, 8, "bold"), bg=PANEL, fg=GRAY
            ).pack(pady=(3, 0))
            tk.Label(
                col,
                textvariable=var,
                font=("Consolas", 15, "bold"),
                bg=PANEL,
                fg=GREEN,
            ).pack(padx=8, pady=(0, 3))

        for col_idx, (label, var, card_attr, lbl_attr) in enumerate([
            ("น้ำหนักเพลา 1 (daN)", self._w1_val, "_w1_card", "_w1_lbl"),
            ("น้ำหนักเพลา 2 (daN)", self._w2_val, "_w2_card", "_w2_lbl"),
        ]):
            card = tk.Frame(
                cards,
                bg=PANEL,
                bd=0,
                highlightbackground="#333",
                highlightthickness=1,
            )
            card.grid(row=1, column=col_idx, sticky="ew", padx=3, pady=(0, 0))
            tk.Label(
                card, text=label, font=(self.UI_FONT, 7, "bold"), bg=PANEL, fg=GRAY
            ).pack(pady=(3, 0))
            val_lbl = tk.Label(
                card,
                textvariable=var,
                font=("Consolas", 15, "bold"),
                bg=PANEL,
                fg=GRAY,
            )
            val_lbl.pack(padx=8, pady=(0, 3))
            setattr(self, card_attr, card)
            setattr(self, lbl_attr, val_lbl)

        # Recorded summary strip (Total Weight & Forces)
        summary = tk.Frame(
            r, bg="#141414", highlightbackground="#2a2a2a", highlightthickness=1
        )
        summary.pack(fill="x", padx=10, pady=(0, 4))
        self._wt_summary_var = tk.StringVar(value="น้ำหนักรวม: --- daN")
        self._force_summary_var = tk.StringVar(value="F1: ---+---  F2: ---+---  F2H: ---+---")
        tk.Label(
            summary,
            textvariable=self._wt_summary_var,
            font=("Consolas", 8, "bold"),
            bg="#141414",
            fg=CYAN,
        ).pack(pady=(3, 0))
        tk.Label(
            summary,
            textvariable=self._force_summary_var,
            font=("Consolas", 8),
            bg="#141414",
            fg="#999999",
        ).pack(pady=(0, 3))

        # Unbal big display
        tk.Label(
            r, text="Unbal (≤ 25%)", font=(self.UI_FONT, 8), bg=BG, fg=GRAY
        ).pack()
        unbal_row = tk.Frame(r, bg=BG)
        unbal_row.pack(pady=(0, 2), padx=10)
        self._unbal_var = tk.StringVar(value="--.-- %")
        self._unbal_lbl = tk.Label(
            unbal_row,
            textvariable=self._unbal_var,
            font=("Consolas", 26, "bold"),
            bg=BG,
            fg=GRAY,
        )
        self._unbal_lbl.pack(side="left", padx=(0, 8))

        self._result_var = tk.StringVar(value="")
        self._result_lbl = tk.Label(
            unbal_row,
            textvariable=self._result_var,
            font=(self.UI_FONT, 10, "bold"),
            bg=BG,
            fg=GRAY,
            padx=8,
            pady=3,
        )
        self._result_lbl.pack(side="left")

        # Current Axle Eff line
        self._axle_eff_var = tk.StringVar(value="Eff เพลาหน้า: --.-- %")
        tk.Label(
            r,
            textvariable=self._axle_eff_var,
            font=(self.UI_FONT, 9),
            bg=BG,
            fg="#cccccc",
        ).pack(pady=(0, 4))

        # Service Brake Total Eff card (>= 50%)
        self._svc_card = tk.Frame(
            r, bg=PANEL, highlightbackground="#333", highlightthickness=1
        )
        self._svc_card.pack(fill="x", padx=10, pady=(0, 5))
        svc_body = tk.Frame(self._svc_card, bg=PANEL)
        svc_body.pack(fill="x", padx=8, pady=4)
        svc_body.columnconfigure(0, weight=0, minsize=126)
        svc_body.columnconfigure(1, weight=1, minsize=62)
        svc_body.columnconfigure(2, weight=0, minsize=78)

        svc_left = tk.Frame(svc_body, bg=PANEL)
        svc_left.grid(row=0, column=0, sticky="w")
        tk.Label(
            svc_left,
            text="เบรกเท้ารวม (≥50%)",
            font=(self.UI_FONT, 8, "bold"),
            bg=PANEL,
            fg=GRAY,
        ).pack(anchor="w")
        self._svc_eff_var = tk.StringVar(value="--.-- %")
        self._svc_eff_lbl = tk.Label(
            svc_left,
            textvariable=self._svc_eff_var,
            font=("Consolas", 20, "bold"),
            bg=PANEL,
            fg=GRAY,
        )
        self._svc_eff_lbl.pack(anchor="w")

        self._svc_icon_lbl = tk.Label(
            svc_body, bg=PANEL, image=self._foot_icons["idle"] or ""
        )
        self._svc_icon_lbl.grid(row=0, column=1, padx=4)

        self._svc_badge_var = tk.StringVar(value="")
        self._svc_badge_lbl = tk.Label(
            svc_body,
            textvariable=self._svc_badge_var,
            font=(self.UI_FONT, 9, "bold"),
            bg=PANEL,
            fg=GRAY,
            anchor="center",
            padx=6,
            pady=2,
        )
        self._svc_badge_lbl.grid(row=0, column=2, sticky="ew")

        # Handbrake Eff card (>= 20%)
        self._hb_card = tk.Frame(
            r, bg=PANEL, highlightbackground="#333", highlightthickness=1
        )
        self._hb_card.pack(fill="x", padx=10, pady=(0, 6))
        hb_body = tk.Frame(self._hb_card, bg=PANEL)
        hb_body.pack(fill="x", padx=8, pady=4)
        hb_body.columnconfigure(0, weight=0, minsize=126)
        hb_body.columnconfigure(1, weight=1, minsize=62)
        hb_body.columnconfigure(2, weight=0, minsize=78)

        hb_left = tk.Frame(hb_body, bg=PANEL)
        hb_left.grid(row=0, column=0, sticky="w")
        tk.Label(
            hb_left,
            text="เบรกมือ (≥20%)",
            font=(self.UI_FONT, 8, "bold"),
            bg=PANEL,
            fg=GRAY,
        ).pack(anchor="w")
        self._hb_eff_var = tk.StringVar(value="--.-- %")
        self._hb_eff_lbl = tk.Label(
            hb_left,
            textvariable=self._hb_eff_var,
            font=("Consolas", 20, "bold"),
            bg=PANEL,
            fg=GRAY,
        )
        self._hb_eff_lbl.pack(anchor="w")

        self._hb_icon_lbl = tk.Label(
            hb_body, bg=PANEL, image=self._hand_icons["idle"] or ""
        )
        self._hb_icon_lbl.grid(row=0, column=1, padx=4)

        self._hb_badge_var = tk.StringVar(value="")
        self._hb_badge_lbl = tk.Label(
            hb_body,
            textvariable=self._hb_badge_var,
            font=(self.UI_FONT, 9, "bold"),
            bg=PANEL,
            fg=GRAY,
            anchor="center",
            padx=6,
            pady=2,
        )
        self._hb_badge_lbl.grid(row=0, column=2, sticky="ew")

        # Buttons
        btn_frame = tk.Frame(r, bg=BG)
        btn_frame.pack(pady=(2, 8), padx=10)
        tk.Button(
            btn_frame,
            text="⚙ Setup Region",
            font=(self.UI_FONT, 8, "bold"),
            bg="#333",
            fg="white",
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
            command=self._start_setup,
        ).pack(side="left", padx=4)

        self._preview_btn = tk.Button(
            btn_frame,
            text="👁 Preview",
            font=(self.UI_FONT, 8, "bold"),
            bg="#252525",
            fg="#cccccc",
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
            command=self._toggle_preview,
        )
        self._preview_btn.pack(side="left", padx=4)

        # Preview Panel (hidden by default)
        self._preview_frame = tk.Frame(
            r, bg="#141414", highlightbackground="#333", highlightthickness=1
        )
        self._prev_info_var = tk.StringVar(value="")
        tk.Label(
            self._preview_frame,
            textvariable=self._prev_info_var,
            font=("Consolas", 8),
            bg="#141414",
            fg="#aaaaaa",
            wraplength=275,
            justify="left",
        ).pack(pady=(6, 4), padx=6)

        grid = tk.Frame(self._preview_frame, bg="#141414")
        grid.pack(padx=8, pady=(0, 8))

        preview_specs = [
            (0, 0, "LF Crop", "_lf_crop_lbl"),
            (0, 1, "RF Crop", "_rf_crop_lbl"),
            (2, 0, "LF Mask", "_lf_mask_lbl"),
            (2, 1, "RF Mask", "_rf_mask_lbl"),
            (4, 0, "Weight Crop", "_wt_crop_lbl"),
            (4, 1, "Weight Mask", "_wt_mask_lbl"),
            (6, 0, "Car Crop", "_car_crop_lbl"),
            (6, 1, "Car Mask", "_car_mask_lbl"),
        ]
        for row_idx, col_idx, title, attr in preview_specs:
            tk.Label(
                grid, text=title, font=(self.UI_FONT, 7), bg="#141414", fg=GRAY
            ).grid(row=row_idx, column=col_idx, padx=4, pady=(0, 1))
            lbl = tk.Label(
                grid,
                bg="#000",
                image=self._blank_thumb,
                width=self.THUMB_W,
                height=self.THUMB_H,
            )
            lbl.grid(row=row_idx + 1, column=col_idx, padx=4, pady=(0, 4))
            setattr(self, attr, lbl)

        if not (self.lf_region and self.rf_region):
            self.status_var.set("⚠ กรุณากด Setup Region ก่อน")

        self._highlight_stage(self.session.stage)
        self._fit_window()

    def _highlight_stage(self, stage):
        for st, btn in self._stage_btns.items():
            if st == stage:
                btn.config(bg="#1f4d2e", fg=GREEN)
            else:
                btn.config(bg="#222222", fg=GRAY)

    def _on_manual_stage(self, stage):
        self.session.set_manual_stage(stage, current_marker=self._last_marker)
        self._highlight_stage(stage)

    def _reset_session(self):
        self.session.reset()
        self._render_metrics(None, None, self.session.update(None, None, None, None))

    def _toggle_preview(self):
        self.show_preview = not self.show_preview
        if self.show_preview:
            self._preview_frame.pack(fill="x", padx=10, pady=(0, 10))
            self._preview_btn.config(bg="#1f4d2e", fg=GREEN)
        else:
            self._preview_frame.pack_forget()
            self._preview_btn.config(bg="#252525", fg="#cccccc")
        self._fit_window()

    def _update_preview(
        self,
        lf_img,
        lf_mask,
        rf_img,
        rf_mask,
        wt_img,
        wt_mask,
        car_img,
        car_mask,
        info_text,
    ):
        if not self.show_preview:
            return
        self._prev_info_var.set(info_text)
        refs = []
        for img, lbl in [
            (lf_img, self._lf_crop_lbl),
            (rf_img, self._rf_crop_lbl),
            (lf_mask, self._lf_mask_lbl),
            (rf_mask, self._rf_mask_lbl),
            (wt_img, self._wt_crop_lbl),
            (wt_mask, self._wt_mask_lbl),
            (car_img, self._car_crop_lbl),
            (car_mask, self._car_mask_lbl),
        ]:
            if img is not None:
                thumb = img.copy()
                thumb.thumbnail((self.THUMB_W, self.THUMB_H), Image.NEAREST)
                tk_img = ImageTk.PhotoImage(thumb)
                lbl.config(image=tk_img, width=self.THUMB_W, height=self.THUMB_H)
                refs.append(tk_img)
            else:
                lbl.config(image=self._blank_thumb, width=self.THUMB_W, height=self.THUMB_H)
        self._preview_refs = refs

    # ── Setup Flow (4 steps) ─────────────────────────────────────────────────
    def _start_setup(self):
        if not HAS_DEPS:
            messagebox.showerror(
                "Error",
                "ไม่พบ dependencies\nกรุณาติดตั้ง: pip install pillow pywin32",
            )
            return
        hwnd, _ = find_window(TARGET_WINDOW_TITLE)
        if not hwnd:
            messagebox.showwarning(
                "ไม่พบ Window",
                f'ไม่พบ window ชื่อ "{TARGET_WINDOW_TITLE}"\nกรุณาเปิดโปรแกรมทดสอบเบรกก่อน',
            )
            return
        self.root.withdraw()
        time.sleep(0.25)
        RegionSelector(
            self.root,
            "1/4  LF (แรงเบรกซ้าย)",
            self._on_lf_selected,
            on_cancel=self._on_setup_cancel,
        )

    def _on_setup_cancel(self):
        self.root.deiconify()

    def _on_lf_selected(self, abs_rect):
        self._pending_lf = abs_rect
        time.sleep(0.2)
        RegionSelector(
            self.root,
            "2/4  RF (แรงเบรกขวา)",
            self._on_rf_selected,
            on_cancel=self._on_setup_cancel,
        )

    def _on_rf_selected(self, abs_rect):
        self._pending_rf = abs_rect
        time.sleep(0.2)
        RegionSelector(
            self.root,
            "3/4  Weight (ช่องน้ำหนัก 5 หลัก มุมขวาล่าง)",
            self._on_weight_selected,
            on_cancel=self._on_setup_cancel,
        )

    def _on_weight_selected(self, abs_rect):
        self._pending_weight = abs_rect
        time.sleep(0.2)
        RegionSelector(
            self.root,
            "4/4  Car Marker (ครอบรูปรถสีเขียวด้านขวา)",
            self._on_car_selected,
            on_cancel=self._on_setup_cancel,
        )

    def _on_car_selected(self, abs_rect):
        self.root.deiconify()
        hwnd, _ = find_window(TARGET_WINDOW_TITLE)
        if not hwnd:
            messagebox.showerror("Error", "ไม่พบ window ขณะ save config")
            return
        wx, wy, _, _ = get_window_rect(hwnd)

        def to_rel(a):
            return [a[0] - wx, a[1] - wy, a[2] - wx, a[3] - wy]

        self.lf_region = to_rel(self._pending_lf)
        self.rf_region = to_rel(self._pending_rf)
        self.weight_region = to_rel(self._pending_weight)
        self.car_region = to_rel(abs_rect)
        save_config(
            {
                "lf_region": self.lf_region,
                "rf_region": self.rf_region,
                "weight_region": self.weight_region,
                "car_region": self.car_region,
            }
        )
        self.session.reset()
        self.status_var.set("✔ Setup เสร็จแล้ว — กำลังอ่านค่า...")

    # ── Scan Loop ────────────────────────────────────────────────────────────
    def _start_scan(self):
        if not HAS_DEPS:
            self.status_var.set("⚠ ไม่พบ dependencies")
            return
        self._scan_loop()

    def _scan_loop(self):
        try:
            self._do_scan()
        except Exception as e:
            self.status_var.set(f"Error: {e}")
        self.root.after(SCAN_INTERVAL_MS, self._scan_loop)

    def _do_scan(self):
        if not self.lf_region or not self.rf_region:
            self.status_var.set("⚠ กรุณากด Setup Region ก่อน")
            return

        hwnd, win_title = find_window(TARGET_WINDOW_TITLE)
        if not hwnd:
            self.status_var.set(f'รอ "{TARGET_WINDOW_TITLE}" window...')
            metrics = self.session.update(None, None, None, None)
            self._render_metrics(None, None, metrics)
            return

        try:
            lf_img = capture_region(hwnd, self.lf_region)
            rf_img = capture_region(hwnd, self.rf_region)
            wt_img = capture_region(hwnd, self.weight_region) if self.weight_region else None
            car_img = capture_region(hwnd, self.car_region) if self.car_region else None
        except Exception:
            self.status_var.set("capture ไม่ได้ — window อาจถูก minimize")
            return

        lf, lf_mask, lf_info = read_number(lf_img)
        rf, rf_mask, rf_info = read_number(rf_img)
        if wt_img is not None:
            wt, wt_mask, wt_info = read_number(wt_img, cyan_only=True)
        else:
            wt, wt_mask, wt_info = None, None, "no-region"

        if car_img is not None:
            marker, car_mask, car_info = detect_car_stage(car_img)
        else:
            marker, car_mask, car_info = None, None, "no-region"

        self._last_marker = marker
        metrics = self.session.update(lf, rf, wt, marker)
        self._render_metrics(lf, rf, metrics)
        self._update_preview(
            lf_img,
            lf_mask,
            rf_img,
            rf_mask,
            wt_img,
            wt_mask,
            car_img,
            car_mask,
            f"{win_title}\nLF:{lf_info} | RF:{rf_info}\nW:{wt_info} | Car:{car_info}",
        )

        if not (self.weight_region and self.car_region):
            self.status_var.set("● อ่าน Unbal (กด Setup เพื่อเพิ่มช่องน้ำหนัก/รูปรถ)")
        elif lf is not None and rf is not None:
            self.status_var.set("● กำลังอ่านแรงเบรก...")
        elif wt is not None:
            self.status_var.set("● กำลังชั่งน้ำหนัก...")
        else:
            self.status_var.set("● รอค่าจากหน้าต่าง Brakes...")

    def _render_metrics(self, lf, rf, m):
        self._highlight_stage(m["stage"])
        self._lf_val.set(str(int(lf)) if lf is not None else "---")
        self._rf_val.set(str(int(rf)) if rf is not None else "---")

        w1_s = str(int(m["w1"])) if m["w1"] is not None else "---"
        w2_s = str(int(m["w2"])) if m["w2"] is not None else "---"
        wt_s = str(int(m["total_weight"])) if m["total_weight"] is not None else "---"
        self._w1_val.set(w1_s)
        self._w2_val.set(w2_s)
        self._w1_lbl.config(fg=CYAN if m["w1"] is not None else GRAY)
        self._w1_card.config(highlightbackground="#2a6f6b" if m["w1"] is not None else "#333")
        self._w2_lbl.config(fg=CYAN if m["w2"] is not None else GRAY)
        self._w2_card.config(highlightbackground="#2a6f6b" if m["w2"] is not None else "#333")
        self._wt_summary_var.set(f"น้ำหนักรวม: {wt_s} daN")

        f1_s = (
            f"{int(m['lf1'])}+{int(m['rf1'])}"
            if (m["lf1"] is not None and m["rf1"] is not None)
            else "---+---"
        )
        f2_s = (
            f"{int(m['lf2'])}+{int(m['rf2'])}"
            if (m["lf2"] is not None and m["rf2"] is not None)
            else "---+---"
        )
        f2h_s = (
            f"{int(m['lf_hb'])}+{int(m['rf_hb'])}"
            if (m["lf_hb"] is not None and m["rf_hb"] is not None)
            else "---+---"
        )
        self._force_summary_var.set(f"F1: {f1_s}  F2: {f2_s}  F2H: {f2h_s}")

        # Unbal
        unbal = m["unbal"]
        if unbal is None:
            self._unbal_var.set("--.-- %")
            self._unbal_lbl.config(fg=GRAY)
            self._result_var.set("")
            self._result_lbl.config(bg=BG)
        else:
            self._unbal_var.set(f"{unbal:.2f} %")
            if unbal <= PASS_THRESHOLD:
                self._unbal_lbl.config(fg=GREEN)
                self._result_var.set("✔ ผ่าน")
                self._result_lbl.config(fg=GREEN, bg="#0a2e0a")
            else:
                self._unbal_lbl.config(fg=RED)
                self._result_var.set("✘ ไม่ผ่าน")
                self._result_lbl.config(fg=RED, bg="#2e0a0a")

        # Current Axle Eff
        stage_names = {
            STAGE_FRONT: "เพลาหน้า",
            STAGE_REAR: "เพลาหลัง",
            STAGE_HANDBRAKE: "เบรกมือ",
        }
        st_name = stage_names.get(m["stage"], "")
        if m["axle_eff"] is None:
            self._axle_eff_var.set(f"Eff {st_name}: --.-- %")
        else:
            self._axle_eff_var.set(f"Eff {st_name}: {m['axle_eff']:.2f} %")

        # Service Brake Total Eff (>= 50%)
        svc = m["service_eff"]
        if svc is None:
            self._svc_eff_var.set("--.-- %")
            self._svc_eff_lbl.config(fg=GRAY)
            self._svc_badge_var.set("")
            self._svc_badge_lbl.config(bg=PANEL)
            if self._foot_icons["idle"]:
                self._svc_icon_lbl.config(image=self._foot_icons["idle"])
        else:
            self._svc_eff_var.set(f"{svc:.2f} %")
            if svc >= SERVICE_EFF_PASS:
                self._svc_eff_lbl.config(fg=GREEN)
                self._svc_badge_var.set("✔ ผ่าน")
                self._svc_badge_lbl.config(fg=GREEN, bg="#0a2e0a")
                if self._foot_icons["pass"]:
                    self._svc_icon_lbl.config(image=self._foot_icons["pass"])
            else:
                self._svc_eff_lbl.config(fg=RED)
                self._svc_badge_var.set("✘ ไม่ผ่าน")
                self._svc_badge_lbl.config(fg=RED, bg="#2e0a0a")
                if self._foot_icons["fail"]:
                    self._svc_icon_lbl.config(image=self._foot_icons["fail"])

        # Handbrake Eff (>= 20%)
        hb = m["handbrake_eff"]
        if hb is None:
            self._hb_eff_var.set("--.-- %")
            self._hb_eff_lbl.config(fg=GRAY)
            self._hb_badge_var.set("")
            self._hb_badge_lbl.config(bg=PANEL)
            if self._hand_icons["idle"]:
                self._hb_icon_lbl.config(image=self._hand_icons["idle"])
        else:
            self._hb_eff_var.set(f"{hb:.2f} %")
            if hb >= HANDBRAKE_EFF_PASS:
                self._hb_eff_lbl.config(fg=GREEN)
                self._hb_badge_var.set("✔ ผ่าน")
                self._hb_badge_lbl.config(fg=GREEN, bg="#0a2e0a")
                if self._hand_icons["pass"]:
                    self._hb_icon_lbl.config(image=self._hand_icons["pass"])
            else:
                self._hb_eff_lbl.config(fg=RED)
                self._hb_badge_var.set("✘ ไม่ผ่าน")
                self._hb_badge_lbl.config(fg=RED, bg="#2e0a0a")
                if self._hand_icons["fail"]:
                    self._hb_icon_lbl.config(image=self._hand_icons["fail"])


# ── Entry Point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    app = BrakeUnbalApp(root)
    root.mainloop()
