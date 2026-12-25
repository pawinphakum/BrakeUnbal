import ctypes
import random
import tkinter as tk
from tkinter import ttk

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# 7-Segment map: (a, b, c, d, e, f, g)
DIGIT_SEGS = {
    "0": (1, 1, 1, 1, 1, 1, 0),
    "1": (0, 1, 1, 0, 0, 0, 0),
    "2": (1, 1, 0, 1, 1, 0, 1),
    "3": (1, 1, 1, 1, 0, 0, 1),
    "4": (0, 1, 1, 0, 0, 1, 1),
    "5": (1, 0, 1, 1, 0, 1, 1),
    "6": (1, 0, 1, 1, 1, 1, 1),
    "7": (1, 1, 1, 0, 0, 0, 0),
    "8": (1, 1, 1, 1, 1, 1, 1),
    "9": (1, 1, 1, 1, 0, 1, 1),
    "-": (0, 0, 0, 0, 0, 0, 1),
}


class SevenSegDisplay(tk.Canvas):
    """Canvas วาดตัวเลข 7-Segment สีฟ้า (Cyan) บนพื้นดำเหมือนโปรแกรม Brakes จริง"""

    def __init__(
        self,
        parent,
        digits=3,
        width=136,
        height=58,
        fg="#20d8c8",
        bg="#262c2e",
        **kwargs,
    ):
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=bg,
            highlightthickness=2,
            highlightbackground="#455056",
            **kwargs,
        )
        self.num_digits = digits
        self.w = width
        self.h = height
        self.fg = fg
        self.off_color = "#2e3639"

    def _draw_hseg(self, x, y, length, thick, color):
        t = thick / 2
        pts = [
            x + t, y,
            x + length - t, y,
            x + length, y + t,
            x + length - t, y + thick,
            x + t, y + thick,
            x, y + t,
        ]
        self.create_polygon(pts, fill=color, outline="")

    def _draw_vseg(self, x, y, length, thick, color):
        t = thick / 2
        pts = [
            x + t, y,
            x + thick, y + t,
            x + thick, y + length - t,
            x + t, y + length,
            x, y + length - t,
            x, y + t,
        ]
        self.create_polygon(pts, fill=color, outline="")

    def set_value(self, value, pad_zero=False, fg=None):
        self.delete("all")
        active_fg = fg if fg is not None else self.fg
        if value is None:
            s = "-" * self.num_digits
        else:
            s = str(int(value))
            if pad_zero:
                s = s.zfill(self.num_digits)
            else:
                s = s.rjust(self.num_digits)

        pad_x = max(5, int(self.w * 0.07))
        pad_y = max(3, int(self.h * 0.11))
        gap = max(4, int(self.w * (0.05 if self.num_digits <= 3 else 0.03)))
        avail_w = self.w - 2 * pad_x - gap * (self.num_digits - 1)
        dw = avail_w / self.num_digits
        dh = self.h - 2 * pad_y
        thick = max(2.5, dh * 0.14)
        seg_gap = 1 if dh < 30 else 2
        half_h = (dh - thick) / 2

        for idx, ch in enumerate(s[-self.num_digits:]):
            ox = pad_x + idx * (dw + gap)
            oy = pad_y
            segs = DIGIT_SEGS.get(ch, (0, 0, 0, 0, 0, 0, 0))
            a, b, c, d, e, f, g = segs

            self._draw_hseg(ox + thick * 0.6, oy, dw - thick * 1.2, thick, active_fg if a else self.off_color)
            self._draw_hseg(ox + thick * 0.6, oy + half_h, dw - thick * 1.2, thick, active_fg if g else self.off_color)
            self._draw_hseg(ox + thick * 0.6, oy + dh - thick, dw - thick * 1.2, thick, active_fg if d else self.off_color)
            self._draw_vseg(ox, oy + thick * 0.5 + seg_gap, half_h - seg_gap, thick, active_fg if f else self.off_color)
            self._draw_vseg(ox + dw - thick, oy + thick * 0.5 + seg_gap, half_h - seg_gap, thick, active_fg if b else self.off_color)
            self._draw_vseg(ox, oy + half_h + thick * 0.5 + seg_gap, half_h - seg_gap, thick, active_fg if e else self.off_color)
            self._draw_vseg(ox + dw - thick, oy + half_h + thick * 0.5 + seg_gap, half_h - seg_gap, thick, active_fg if c else self.off_color)


class CarMarkerCanvas(tk.Canvas):
    """Canvas วาดรูปรถสีเขียวด้านขวาพร้อมสามเหลี่ยมสีเหลืองบอกขั้นตอนเหมือนเครื่องจริง"""

    def __init__(self, parent, width=96, height=150, **kwargs):
        super().__init__(
            parent,
            width=width,
            height=height,
            bg="#1b2024",
            highlightthickness=0,
            **kwargs,
        )
        self.w = width
        self.h = height
        self._draw_car()

    def _draw_car(self):
        self.delete("all")
        x1, y1, x2, y2 = 16, 10, self.w - 16, self.h - 10
        # Green body
        self.create_rectangle(x1, y1, x2, y2, fill="#228b22", outline="#32cd32", width=2)
        # Windshield & rear glass
        self.create_rectangle(x1 + 8, y1 + 18, x2 - 8, y1 + 40, fill="#2e9e3e", outline="#66ee66")
        self.create_rectangle(x1 + 10, y2 - 34, x2 - 10, y2 - 16, fill="#2e9e3e", outline="#66ee66")
        # Axles & driveshaft
        cx = (x1 + x2) / 2
        self.create_line(x1 + 4, y1 + 26, x2 - 4, y1 + 26, fill="#d8f0d8", width=2)
        self.create_line(x1 + 4, y2 - 22, x2 - 4, y2 - 22, fill="#d8f0d8", width=2)
        self.create_line(cx, y1 + 26, cx, y2 - 22, fill="#d8f0d8", width=2)

    def set_marker(self, stage, visible=True):
        self._draw_car()
        if not visible or not stage:
            return
        x1, y1, x2, y2 = 16, 10, self.w - 16, self.h - 10
        cx = (x1 + x2) / 2
        ch = y2 - y1

        if stage == "front":
            # Yellow triangle pointing up at front axle (y ~ 0.20..0.31)
            ty = y1 + ch * 0.20
            by = y1 + ch * 0.31
            self.create_polygon(cx, ty, cx - 12, by, cx + 12, by, fill="#f5e642", outline="")
        elif stage == "rear":
            # Yellow triangle pointing up at rear axle (y ~ 0.83..0.94)
            ty = y1 + ch * 0.83
            by = y1 + ch * 0.94
            self.create_polygon(cx, ty, cx - 12, by, cx + 12, by, fill="#f5e642", outline="")
        elif stage == "handbrake":
            # Center triangle pointing up (กลางรถ: y ~ 0.45..0.56)
            ty = y1 + ch * 0.45
            by = y1 + ch * 0.56
            self.create_polygon(cx, ty, cx - 12, by, cx + 12, by, fill="#f5e642", outline="")
            # Rear triangle pointing up (เพลาหลัง: y ~ 0.83..0.94)
            rty = y1 + ch * 0.83
            rby = y1 + ch * 0.94
            self.create_polygon(cx, rty, cx - 12, rby, cx + 12, rby, fill="#f5e642", outline="")


class BrakesSimulator:
    def __init__(self, root):
        self.root = root
        self.root.title("Brakes")
        self.root.configure(bg="#1e1e24")
        self.root.resizable(False, False)

        self.stage = tk.StringVar(value="front")
        self.mode = tk.StringVar(value="weigh")  # "weigh" or "brake"
        self.lf_val = tk.IntVar(value=212)
        self.rf_val = tk.IntVar(value=219)
        self.wt_val = tk.IntVar(value=583)
        self.auto_fluctuate = tk.BooleanVar(value=False)
        self.leading_zeros = tk.BooleanVar(value=True)
        self.blink_marker = tk.BooleanVar(value=False)
        self._blink_on = True

        # Stored vehicle values for computing integer Eff / Veh Eff on simulator
        self._w1 = 583
        self._w2 = 368
        self._f1 = 431
        self._f2 = 198
        self._f_hb = 200

        self._build_ui()
        self._redraw_displays()
        self._tick()

    def _build_ui(self):
        # 1. Header
        header = tk.Frame(self.root, bg="#2b2d42", height=36)
        header.pack(fill="x")
        tk.Label(
            header,
            text="📟 Machine Simulator (Brakes - 2 Axle + Handbrake)",
            font=("Segoe UI", 10, "bold"),
            bg="#2b2d42",
            fg="#edf2f4",
        ).pack(pady=7)

        # 2. Machine Screen Area (mirrors real Brakes layout)
        screen = tk.Frame(self.root, bg="#1b2024", padx=10, pady=10)
        screen.pack(fill="x", padx=12, pady=8)

        # Top row: Main LF/RF/Eff/Unbal blue panel + CarMarkerCanvas on right
        top_row = tk.Frame(screen, bg="#1b2024")
        top_row.pack(fill="x")

        panel = tk.Frame(top_row, bg="#88b0c8", bd=2, relief="ridge", padx=10, pady=8)
        panel.pack(side="left", fill="both", expand=True)

        # Eff top row
        eff_row = tk.Frame(panel, bg="#88b0c8")
        eff_row.pack()
        tk.Label(eff_row, text="Eff", font=("Segoe UI", 11, "bold"), bg="#88b0c8", fg="#f0f6fa").pack(side="left", padx=4)
        self.eff_disp = SevenSegDisplay(eff_row, digits=2, width=76, height=40, fg="#f5e642")
        self.eff_disp.pack(side="left")
        tk.Label(eff_row, text="%", font=("Segoe UI", 11, "bold"), bg="#88b0c8", fg="#f0f6fa").pack(side="left", padx=4)

        # LF / daN / RF row
        mid_row = tk.Frame(panel, bg="#88b0c8")
        mid_row.pack(fill="x", pady=4)

        lf_col = tk.Frame(mid_row, bg="#88b0c8")
        lf_col.pack(side="left", expand=True)
        tk.Label(lf_col, text="LF", font=("Segoe UI", 11, "bold"), bg="#88b0c8", fg="#f0f6fa").pack(anchor="w")
        self.lf_disp = SevenSegDisplay(lf_col, digits=3, width=128, height=54)
        self.lf_disp.pack()

        tk.Label(mid_row, text="daN", font=("Segoe UI", 11, "bold"), bg="#88b0c8", fg="#f0f6fa").pack(side="left", padx=6, pady=(16, 0))

        rf_col = tk.Frame(mid_row, bg="#88b0c8")
        rf_col.pack(side="left", expand=True)
        tk.Label(rf_col, text="RF", font=("Segoe UI", 11, "bold"), bg="#88b0c8", fg="#f0f6fa").pack(anchor="w")
        self.rf_disp = SevenSegDisplay(rf_col, digits=3, width=128, height=54)
        self.rf_disp.pack()

        # Unbal row
        unbal_row = tk.Frame(panel, bg="#88b0c8")
        unbal_row.pack()
        tk.Label(unbal_row, text="Unbal", font=("Segoe UI", 11, "bold"), bg="#88b0c8", fg="#f0f6fa").pack(side="left", padx=4)
        self.unbal_disp = SevenSegDisplay(unbal_row, digits=2, width=76, height=40, fg="#00e640")
        self.unbal_disp.pack(side="left")
        tk.Label(unbal_row, text="%", font=("Segoe UI", 11, "bold"), bg="#88b0c8", fg="#f0f6fa").pack(side="left", padx=4)

        # Right car canvas
        self.car_canvas = CarMarkerCanvas(top_row, width=96, height=166)
        self.car_canvas.pack(side="right", padx=(8, 0))

        # Bottom row: Left (Veh Eff / Icon) + Right (Weight 5-digit OR Graph)
        bot_row = tk.Frame(screen, bg="#1b2024")
        bot_row.pack(fill="x", pady=(8, 0))

        # Bottom-left panel
        self.bl_panel = tk.Frame(bot_row, bg="#88b0c8", bd=2, relief="ridge", width=180, height=120)
        self.bl_panel.pack(side="left", fill="both", padx=(0, 8))
        self.bl_panel.pack_propagate(False)

        self.weigh_icon_lbl = tk.Label(
            self.bl_panel, text="⚖ WEIGHING", font=("Segoe UI", 12, "bold"), bg="#5a2020", fg="#f0f6fa"
        )
        self.veh_eff_frame = tk.Frame(self.bl_panel, bg="#88b0c8")
        r1 = tk.Frame(self.veh_eff_frame, bg="#88b0c8")
        r1.pack(pady=(6, 2))
        tk.Label(r1, text="!", font=("Segoe UI", 12, "bold"), bg="#88b0c8", fg="#f0f6fa", width=2).pack(side="left")
        self.veh_svc_disp = SevenSegDisplay(r1, digits=2, width=70, height=34, fg="#00e640")
        self.veh_svc_disp.pack(side="left")
        tk.Label(r1, text="%", font=("Segoe UI", 10, "bold"), bg="#88b0c8", fg="#f0f6fa").pack(side="left", padx=2)

        r2 = tk.Frame(self.veh_eff_frame, bg="#88b0c8")
        r2.pack(pady=(2, 2))
        tk.Label(r2, text="✋", font=("Segoe UI", 10, "bold"), bg="#88b0c8", fg="#f0f6fa", width=2).pack(side="left")
        self.veh_hb_disp = SevenSegDisplay(r2, digits=2, width=70, height=34, fg="#f5e642")
        self.veh_hb_disp.pack(side="left")
        tk.Label(r2, text="%", font=("Segoe UI", 10, "bold"), bg="#88b0c8", fg="#f0f6fa").pack(side="left", padx=2)
        tk.Label(self.veh_eff_frame, text="Veh Eff", font=("Segoe UI", 10, "bold"), bg="#88b0c8", fg="#f0f6fa").pack()

        # Bottom-right panel (Weight 5-digit OR Graph)
        self.br_panel = tk.Frame(bot_row, bg="#88b0c8", bd=2, relief="ridge", height=120)
        self.br_panel.pack(side="left", fill="both", expand=True)
        self.br_panel.pack_propagate(False)

        self.wt_box_frame = tk.Frame(self.br_panel, bg="#88b0c8")
        self.wt_disp = SevenSegDisplay(self.wt_box_frame, digits=5, width=210, height=56)
        self.wt_disp.pack(pady=(18, 2))
        tk.Label(self.wt_box_frame, text="daN", font=("Segoe UI", 11, "bold"), bg="#88b0c8", fg="#f0f6fa").pack()

        self.graph_canvas = tk.Canvas(self.br_panel, bg="#1d2226", highlightthickness=0)

        # 3. Controls
        ctrl = tk.LabelFrame(
            self.root,
            text=" Controls / Workflow Presets ",
            font=("Segoe UI", 9, "bold"),
            bg="#1e1e24",
            fg="#a0a0b0",
            bd=1,
            relief="solid",
            padx=10,
            pady=8,
        )
        ctrl.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        # Step presets (real car flow)
        p_row1 = tk.Frame(ctrl, bg="#1e1e24")
        p_row1.pack(fill="x", pady=2)
        presets_1 = [
            ("1. ชั่งหน้า 583", lambda: self.apply_step("front", "weigh", wt=583)),
            ("2. เบรกหน้า 212/219", lambda: self.apply_step("front", "brake", lf=212, rf=219)),
            ("3. ชั่งหลัง 368", lambda: self.apply_step("rear", "weigh", wt=368)),
        ]
        for txt, cmd in presets_1:
            tk.Button(p_row1, text=txt, font=("Segoe UI", 8), bg="#2b2d42", fg="white", relief="flat", padx=6, pady=3, cursor="hand2", command=cmd).pack(side="left", padx=2)

        p_row2 = tk.Frame(ctrl, bg="#1e1e24")
        p_row2.pack(fill="x", pady=2)
        presets_2 = [
            ("4. เบรกหลัง 89/109", lambda: self.apply_step("rear", "brake", lf=89, rf=109)),
            ("5. เบรกมือ 108/92", lambda: self.apply_step("handbrake", "brake", lf=108, rf=92)),
            ("Fail ปัดเศษ (49.7%)", lambda: self.apply_step("rear", "brake", lf=21, rf=21)),
            ("Fail มือ (19.7%)", lambda: self.apply_step("handbrake", "brake", lf=94, rf=93)),
        ]
        for txt, cmd in presets_2:
            bg_c = "#8b1e2d" if "Fail" in txt else "#2b2d42"
            tk.Button(p_row2, text=txt, font=("Segoe UI", 8), bg=bg_c, fg="white", relief="flat", padx=6, pady=3, cursor="hand2", command=cmd).pack(side="left", padx=2)

        # Stage & Mode radios
        m_row = tk.Frame(ctrl, bg="#1e1e24")
        m_row.pack(fill="x", pady=(6, 2))
        for val, lbl in [("front", "Front"), ("rear", "Rear"), ("handbrake", "Handbrake")]:
            tk.Radiobutton(
                m_row, text=lbl, value=val, variable=self.stage, command=self._on_stage_change,
                bg="#1e1e24", fg="#edf2f4", selectcolor="#2b2d42", activebackground="#1e1e24", font=("Segoe UI", 8)
            ).pack(side="left", padx=4)
        for val, lbl in [("weigh", "Weighing"), ("brake", "Braking")]:
            rb = tk.Radiobutton(
                m_row, text=lbl, value=val, variable=self.mode, command=self._redraw_displays,
                bg="#1e1e24", fg="#20d8c8", disabledforeground="#555555",
                selectcolor="#2b2d42", activebackground="#1e1e24", font=("Segoe UI", 8)
            )
            rb.pack(side="right", padx=4)
            if val == "weigh":
                self.weigh_radio = rb

        # Sliders
        for label, var, to_val in [
            ("LF Force:", self.lf_val, 450),
            ("RF Force:", self.rf_val, 450),
            ("Weight:", self.wt_val, 999),
        ]:
            f = tk.Frame(ctrl, bg="#1e1e24")
            f.pack(fill="x", pady=2)
            tk.Label(f, text=label, width=9, anchor="w", bg="#1e1e24", fg="#edf2f4", font=("Segoe UI", 8)).pack(side="left")
            sc = ttk.Scale(
                f, from_=0, to=to_val, variable=var, orient="horizontal",
                command=lambda v, vr=var: self._on_slider(vr, v)
            )
            sc.pack(side="left", fill="x", expand=True, padx=8)
            if var is self.wt_val:
                self.wt_scale = sc
            tk.Label(f, textvariable=var, width=4, bg="#1e1e24", fg="#edf2f4", font=("Consolas", 9, "bold")).pack(side="right")

        # Options
        opt_row = tk.Frame(ctrl, bg="#1e1e24")
        opt_row.pack(fill="x", pady=(4, 0))
        for text, var, cmd in [
            ("Leading Zeros", self.leading_zeros, self._redraw_displays),
            ("Auto Fluctuate", self.auto_fluctuate, None),
            ("Blink Marker", self.blink_marker, None),
        ]:
            tk.Checkbutton(
                opt_row, text=text, variable=var, command=cmd,
                font=("Segoe UI", 8), bg="#1e1e24", fg="#edf2f4",
                selectcolor="#2b2d42", activebackground="#1e1e24", activeforeground="#edf2f4",
            ).pack(side="left", padx=6)

    def _draw_graph(self):
        c = self.graph_canvas
        c.delete("all")
        w = max(200, c.winfo_width() or 240)
        h = max(100, c.winfo_height() or 116)
        # White grid lines
        for i in range(1, 4):
            y = int(h * i / 4)
            c.create_line(24, y, w - 6, y, fill="#dddddd", width=1)
        for i in range(1, 5):
            x = 24 + int((w - 30) * i / 5)
            c.create_line(x, 6, x, h - 14, fill="#dddddd", width=1)
        # Y-axis labels
        c.create_text(12, 16, text="200", fill="white", font=("Consolas", 7))
        c.create_text(12, h // 2, text="100", fill="white", font=("Consolas", 7))
        # Magenta (Left) and White (Right) curves
        c.create_line(24, h - 16, w * 0.45, h - 16, w * 0.65, h * 0.35, w * 0.80, h * 0.30, w * 0.90, h - 16, fill="#d838c8", width=2, smooth=True)
        c.create_line(24, h - 16, w * 0.45, h - 16, w * 0.68, h * 0.40, w * 0.82, h * 0.20, w * 0.92, h - 16, fill="#ffffff", width=2, smooth=True)

    def _update_mode_controls(self):
        is_hb = self.stage.get() == "handbrake"
        self.weigh_radio.config(state="disabled" if is_hb else "normal")
        self.wt_scale.state(["disabled"] if is_hb else ["!disabled"])

    def _on_stage_change(self):
        st = self.stage.get()
        if st == "handbrake":
            self.mode.set("brake")
        else:
            self.mode.set("weigh")
            self.wt_val.set(self._w1 if st == "front" else self._w2)
        self._update_mode_controls()
        self._redraw_displays()

    def apply_step(self, stage, mode, lf=None, rf=None, wt=None):
        self.stage.set(stage)
        self.mode.set(mode)
        if wt is not None:
            self.wt_val.set(wt)
            if stage == "front":
                self._w1 = wt
            elif stage == "rear":
                self._w2 = wt
        if lf is not None:
            self.lf_val.set(lf)
        if rf is not None:
            self.rf_val.set(rf)
        if mode == "brake" and lf is not None and rf is not None:
            if stage == "front":
                self._f1 = lf + rf
            elif stage == "rear":
                self._f2 = lf + rf
            elif stage == "handbrake":
                self._f_hb = lf + rf
        self._update_mode_controls()
        self._redraw_displays()

    def _on_slider(self, var, val):
        st = self.stage.get()
        if var is self.wt_val and st == "handbrake":
            return
        iv = int(float(val))
        var.set(iv)
        if var is self.wt_val:
            if st == "front":
                self._w1 = iv
            elif st == "rear":
                self._w2 = iv
        elif self.mode.get() == "brake":
            total_f = self.lf_val.get() + self.rf_val.get()
            if st == "front":
                self._f1 = total_f
            elif st == "rear":
                self._f2 = total_f
            elif st == "handbrake":
                self._f_hb = total_f
        self._redraw_displays()

    def _sync_current_values(self):
        st = self.stage.get()
        mode = self.mode.get()
        if mode == "weigh":
            wt = self.wt_val.get()
            if wt > 0:
                if st == "front":
                    self._w1 = wt
                elif st == "rear":
                    self._w2 = wt
        else:
            total_f = self.lf_val.get() + self.rf_val.get()
            if st == "front":
                self._f1 = total_f
            elif st == "rear":
                self._f2 = total_f
            elif st == "handbrake":
                self._f_hb = total_f

    def _redraw_displays(self):
        self._update_mode_controls()
        self._sync_current_values()
        pad = self.leading_zeros.get()
        st = self.stage.get()
        mode = self.mode.get()
        self.car_canvas.set_marker(st, visible=self._blink_on)

        if mode == "weigh":
            self.lf_disp.set_value(None)
            self.rf_disp.set_value(None)
            self.eff_disp.set_value(None)
            self.unbal_disp.set_value(None)

            self.veh_eff_frame.pack_forget()
            self.weigh_icon_lbl.pack(fill="both", expand=True, padx=14, pady=14)

            self.graph_canvas.pack_forget()
            self.wt_box_frame.pack(fill="both", expand=True)
            wt = self.wt_val.get()
            self.wt_disp.set_value(wt if wt > 0 else None, pad_zero=True)
        else:
            lf = self.lf_val.get()
            rf = self.rf_val.get()
            self.lf_disp.set_value(lf, pad_zero=pad)
            self.rf_disp.set_value(rf, pad_zero=pad)

            mx = max(lf, rf)
            unbal = round((mx - min(lf, rf)) / mx * 100) if mx > 0 else 0
            self.unbal_disp.set_value(unbal)

            w_tot = self._w1 + self._w2
            if st == "front" and self._w1 > 0:
                eff = round((lf + rf) / self._w1 * 100)
            elif st == "rear" and self._w2 > 0:
                eff = round((lf + rf) / self._w2 * 100)
            elif st == "handbrake" and w_tot > 0:
                eff = round((lf + rf) / w_tot * 100)
            else:
                eff = None
            self.eff_disp.set_value(eff)

            self.weigh_icon_lbl.pack_forget()
            self.veh_eff_frame.pack(fill="both", expand=True)
            svc_eff = round((self._f1 + self._f2) / w_tot * 100) if w_tot > 0 else None
            hb_eff = round(self._f_hb / w_tot * 100) if w_tot > 0 else None
            self.veh_svc_disp.set_value(svc_eff if st in ("rear", "handbrake") else None)
            self.veh_hb_disp.set_value(hb_eff if st == "handbrake" else None)

            self.wt_box_frame.pack_forget()
            self.graph_canvas.pack(fill="both", expand=True, padx=4, pady=4)
            self._draw_graph()

    def _tick(self):
        if self.blink_marker.get():
            self._blink_on = not self._blink_on
            self.car_canvas.set_marker(self.stage.get(), visible=self._blink_on)
        else:
            self._blink_on = True

        if self.auto_fluctuate.get() and self.mode.get() == "brake":
            dlf = random.choice([-3, -2, -1, 0, 1, 2, 3])
            drf = random.choice([-3, -2, -1, 0, 1, 2, 3])
            self.lf_val.set(max(0, min(450, self.lf_val.get() + dlf)))
            self.rf_val.set(max(0, min(450, self.rf_val.get() + drf)))
            self._redraw_displays()
        self.root.after(800, self._tick)


if __name__ == "__main__":
    root = tk.Tk()
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Horizontal.TScale", background="#1e1e24", troughcolor="#333", bordercolor="#444")
    app = BrakesSimulator(root)
    root.mainloop()
