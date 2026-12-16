"""
AURORA FACE ID  v6.0
Butunlay yangi dizayn — Glassmorphism + Aurora gradient
Rang: binafsha / yashil / oltin  (NEXUS ko'k-cyan dan TAMOMAN farqli)
Yangiliklar:
  - Hologram grid overlay (kamera ustida)
  - Orbital logo animatsiyasi
  - Yulduzcha zarrachalar (video ustida)
  - Threat-level indicator (xavf darajasi)
  - Biometrik skanerlash progress bar
  - Sweep + glow radar
  - Shimmer neyron pipeline
  - Yumaloq burchaklar, zamonaviy kartochkalar
"""

import customtkinter as ctk
import cv2
from PIL import Image, ImageTk
from deepface import DeepFace
import threading, queue, os, time, math, random, re

ctk.set_appearance_mode("dark")
DB_PATH      = "database"
DETECT_EVERY = 2.0

# ── AURORA RANGLAR (NEXUS dan tamoman boshqa) ─────────────────
BG    = "#0d0814"
BG2   = "#110d1c"
CARD  = "#1a1228"
CARD2 = "#201535"
BDR   = "#2d1f4a"
BDR2  = "#3d2a66"

VIOLET  = "#9d4edd"
VDIM    = "#5c2d91"
EMERALD = "#06d6a0"
EMID    = "#048a68"
AMBER   = "#ffb347"
ROSE    = "#ff4d8d"
SKY     = "#38bdf8"
WHITE   = "#e2d9f3"
MUTED   = "#6b5c8a"

TRACK_COLORS = [EMERALD, VIOLET, AMBER, ROSE, SKY, "#a78bfa", "#34d399"]

def hex2bgr(h):
    h = h.lstrip("#")
    return int(h[4:], 16), int(h[2:4], 16), int(h[:2], 16)

def lerp_c(h1, h2, t):
    def p(h):
        h = h.lstrip("#")
        return int(h[:2], 16), int(h[2:4], 16), int(h[4:], 16)
    r1,g1,b1 = p(h1); r2,g2,b2 = p(h2)
    return f"#{int(r1+(r2-r1)*t):02x}{int(g1+(g2-g1)*t):02x}{int(b1+(b2-b1)*t):02x}"

# ── TRACKER ───────────────────────────────────────────────────
class Tracker:
    def __init__(self):
        self.tracks = {}; self.nid = 0; self.max_age = 8

    def _iou(self, a, b):
        ax,ay,aw,ah = a; bx,by,bw,bh = b
        ix = max(0, min(ax+aw, bx+bw) - max(ax, bx))
        iy = max(0, min(ay+ah, by+bh) - max(ay, by))
        inter = ix*iy; union = aw*ah + bw*bh - inter
        return inter/union if union > 0 else 0

    def _cdist(self, a, b):
        ax,ay,aw,ah = a; bx,by,bw,bh = b
        return math.hypot(ax+aw/2-bx-bw/2, ay+ah/2-by-bh/2)

    def update(self, dets):
        new = {}; used = set()
        for box, name, match, status in dets:
            best_id = None; best_sc = 0.12
            for tid, tr in self.tracks.items():
                if tid in used: continue
                iou = self._iou(box, tr["box"])
                w_avg = (box[2]+tr["box"][2])/2
                cn = max(0, 1-self._cdist(box, tr["box"])/(w_avg*2.5))
                sc = iou*0.65 + cn*0.35
                if sc > best_sc: best_id = tid; best_sc = sc
            if best_id is None: best_id = self.nid; self.nid += 1
            used.add(best_id)
            col = self.tracks.get(best_id, {}).get("col", TRACK_COLORS[best_id % len(TRACK_COLORS)])
            new[best_id] = {"box":box,"name":name,"match":match,
                            "status":status,"age":self.max_age,"col":col}
        for tid, tr in self.tracks.items():
            if tid not in new:
                tr["age"] -= 1
                if tr["age"] > 0: new[tid] = tr
        self.tracks = new
        return self.tracks

# ── ASOSIY ILOVA ──────────────────────────────────────────────
class AuroraApp(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("AURORA FACE ID  ·  v6.0")
        self.geometry("1640x930")
        self.configure(fg_color=BG)
        self.resizable(True, True)

        self.cap = cv2.VideoCapture(0)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,  1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        self.rq        = queue.Queue(maxsize=3)
        self.tracker   = Tracker()
        self.proc      = False
        self.proc_lock = threading.Lock()
        self.last_t    = 0
        self.log_buf   = []

        self.tick         = 0.0
        self.scan_y       = 0.0
        self.spin_a       = 0.0
        self.orb_a        = 0.0
        self.pulse_r      = []
        self.particles    = self._init_particles()
        self.threat_level = 0          # 0-5 xavf darajasi
        self.scan_prog    = 0.0        # biometrik skanerlash
        self.scan_active  = False
        self.grid_off     = 0          # hologram grid offset
        self.shimmer      = [random.random() for _ in range(4)]

        self.fcnt = 0; self.fps = 0; self.fps_t = time.time()

        self._ui()
        self._load_db()
        self._anim()
        self._feed()
        self.after(500, self._clock)

    def _init_particles(self):
        return [{"x": random.random(), "y": random.random(),
                 "vx": (random.random()-0.5)*0.0007,
                 "vy": (random.random()-0.5)*0.0007,
                 "a":  random.random()*6.28} for _ in range(30)]

    # ══════════════════════════════════════════════════════════
    #  UI
    # ══════════════════════════════════════════════════════════
    def _ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ── SOL PANEL ─────────────────────────────────────────
        lp = ctk.CTkFrame(self, width=236, fg_color=BG2,
                          border_color=BDR2, border_width=1, corner_radius=18)
        lp.grid(row=0, column=0, sticky="nsew", padx=(8,0), pady=8)
        lp.grid_propagate(False)

        # Orbital logo canvas
        self.orb_cv = ctk.CTkCanvas(lp, width=86, height=86, bg=BG2, highlightthickness=0)
        self.orb_cv.pack(pady=(18,4))

        ctk.CTkLabel(lp, text="AURORA  ID",
                     font=("Georgia",15,"bold"), text_color=WHITE).pack()
        self.ver_lbl = ctk.CTkLabel(lp, text="◈  FACE RECOGNITION  v6.0",
                                    font=("Courier",7), text_color=MUTED)
        self.ver_lbl.pack(pady=(1,10))
        self._sep(lp)

        # Counter
        cf = ctk.CTkFrame(lp, fg_color=CARD2, border_color=BDR2, border_width=1, corner_radius=12)
        cf.pack(fill="x", padx=12, pady=8)
        row = ctk.CTkFrame(cf, fg_color="transparent")
        row.pack(pady=10, padx=14)
        ctk.CTkLabel(row, text="ANIQLANGAN", font=("Courier",7), text_color=MUTED).pack(side="left", padx=(0,10))
        self.cnt_lbl = ctk.CTkLabel(row, text="0", font=("Georgia",28,"bold"), text_color=EMERALD)
        self.cnt_lbl.pack(side="left")
        ctk.CTkLabel(row, text="YUZLAR", font=("Courier",7), text_color=MUTED).pack(
            side="left", padx=(4,0), anchor="s", pady=(0,4))
        self._sep(lp)

        # Threat level (yangilik)
        thr = ctk.CTkFrame(lp, fg_color=CARD, border_color=BDR, border_width=1, corner_radius=8)
        thr.pack(fill="x", padx=12, pady=(0,6))
        ctk.CTkLabel(thr, text="XAVF DARAJASI", font=("Courier",7), text_color=MUTED).pack(
            anchor="w", padx=10, pady=(6,2))
        self.threat_cv = ctk.CTkCanvas(thr, height=20, bg=CARD, highlightthickness=0)
        self.threat_cv.pack(fill="x", padx=10, pady=(0,8))
        self._sep(lp)

        # DB list
        ctk.CTkLabel(lp, text="  ❋  MA'LUMOTLAR BAZASI",
                     font=("Courier",7), text_color=MUTED).pack(anchor="w", padx=12, pady=(6,3))
        self.db_scroll = ctk.CTkScrollableFrame(lp, fg_color="transparent",
                                                scrollbar_button_color=BDR2,
                                                scrollbar_button_hover_color=VIOLET)
        self.db_scroll.pack(fill="both", expand=True, padx=8, pady=2)
        self._sep(lp)

        # System bars
        ctk.CTkLabel(lp, text="  ▲  TIZIM",
                     font=("Courier",7), text_color=MUTED).pack(anchor="w", padx=12, pady=(4,2))
        self.sys_cv = ctk.CTkCanvas(lp, height=96, bg=BG2, highlightthickness=0)
        self.sys_cv.pack(fill="x", padx=10, pady=(0,12))

        # ── MARKAZ ────────────────────────────────────────────
        cf2 = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        cf2.grid(row=0, column=1, sticky="nsew", padx=6, pady=8)
        cf2.grid_rowconfigure(0, weight=1)
        cf2.grid_columnconfigure(0, weight=1)

        vid_wrap = ctk.CTkFrame(cf2, fg_color=CARD, border_color=BDR2,
                                border_width=1, corner_radius=16)
        vid_wrap.grid(row=0, column=0, sticky="nsew", pady=(0,5))
        vid_wrap.grid_rowconfigure(0, weight=1)
        vid_wrap.grid_columnconfigure(0, weight=1)

        self.vid = ctk.CTkCanvas(vid_wrap, bg="#070511", highlightthickness=0, cursor="crosshair")
        self.vid.grid(row=0, column=0, sticky="nsew", padx=2, pady=2)

        # Biometrik skanerlash bar (yangilik)
        self.scan_cv = ctk.CTkCanvas(cf2, height=7, bg=BG, highlightthickness=0)
        self.scan_cv.grid(row=1, column=0, sticky="ew", pady=(0,4))

        # Status bar
        sb = ctk.CTkFrame(cf2, fg_color=CARD, border_color=BDR2,
                          border_width=1, corner_radius=12, height=44)
        sb.grid(row=2, column=0, sticky="ew")
        sb.grid_propagate(False)
        sb.grid_columnconfigure(2, weight=1)

        self.dot_cv = ctk.CTkCanvas(sb, width=20, height=20, bg=CARD, highlightthickness=0)
        self.dot_cv.grid(row=0, column=0, padx=(14,4), pady=12)
        ctk.CTkLabel(sb, text="JONLI EFIR", font=("Courier",8), text_color=EMERALD).grid(
            row=0, column=1, sticky="w", padx=(0,10))
        self.status_lbl = ctk.CTkLabel(sb, text="◈ ISHGA TUSHMOQDA...",
                                       font=("Courier",8), text_color=MUTED)
        self.status_lbl.grid(row=0, column=2, sticky="w", padx=4)
        self.conf_lbl = ctk.CTkLabel(sb, text="ISHONCH: 0.0%",
                                     font=("Courier",8), text_color=VIOLET, width=132)
        self.conf_lbl.grid(row=0, column=3, padx=4)
        self.fps_lbl = ctk.CTkLabel(sb, text="0 FPS",
                                    font=("Courier",8), text_color=MUTED, width=54)
        self.fps_lbl.grid(row=0, column=4, padx=4)
        self.clk_lbl = ctk.CTkLabel(sb, text="00:00:00",
                                    font=("Courier",10,"bold"), text_color=AMBER, width=80)
        self.clk_lbl.grid(row=0, column=5, padx=(4,14))

        # ── O'NG PANEL ────────────────────────────────────────
        rp = ctk.CTkFrame(self, width=306, fg_color=BG2,
                          border_color=BDR2, border_width=1, corner_radius=18)
        rp.grid(row=0, column=2, sticky="nsew", padx=(0,8), pady=8)
        rp.grid_propagate(False)

        ctk.CTkLabel(rp, text="  ◎  JONLI ANIQLANGANLAR",
                     font=("Courier",7), text_color=MUTED).pack(anchor="w", padx=14, pady=(14,4))
        self.card_frame = ctk.CTkScrollableFrame(rp, fg_color="transparent",
                                                 scrollbar_button_color=BDR2,
                                                 scrollbar_button_hover_color=VIOLET, height=262)
        self.card_frame.pack(fill="x", padx=10, pady=4)
        self.det_cards = {}
        self._sep(rp)

        ctk.CTkLabel(rp, text="  ◉  ORBITAL RADAR",
                     font=("Courier",7), text_color=MUTED).pack(anchor="w", padx=14, pady=(6,3))
        self.radar_cv = ctk.CTkCanvas(rp, height=134, bg=BG2, highlightthickness=0)
        self.radar_cv.pack(fill="x", padx=12, pady=(0,4))
        self._sep(rp)

        ctk.CTkLabel(rp, text="  ◈  NEYRON PIPELINE",
                     font=("Courier",7), text_color=MUTED).pack(anchor="w", padx=14, pady=(6,3))
        self.nn_cv = ctk.CTkCanvas(rp, height=90, bg=BG2, highlightthickness=0)
        self.nn_cv.pack(fill="x", padx=12, pady=(0,4))
        self._sep(rp)

        ctk.CTkLabel(rp, text="  ≡  FAOLLIK JURNALI",
                     font=("Courier",7), text_color=MUTED).pack(anchor="w", padx=14, pady=(4,3))
        self.log_box = ctk.CTkTextbox(rp, fg_color=CARD, border_color=BDR2, border_width=1,
                                      text_color=VIOLET, font=("Courier",8),
                                      corner_radius=10, activate_scrollbars=False)
        self.log_box.pack(fill="both", expand=True, padx=10, pady=(0,12))
        self.log_box.configure(state="disabled")

    def _sep(self, p):
        ctk.CTkFrame(p, height=1, fg_color=BDR).pack(fill="x", padx=10, pady=4)

    # ══════════════════════════════════════════════════════════
    #  DATABASE
    # ══════════════════════════════════════════════════════════
    def _load_db(self):
        for w in self.db_scroll.winfo_children(): w.destroy()
        if not os.path.exists(DB_PATH): os.makedirs(DB_PATH)
        files = sorted([f for f in os.listdir(DB_PATH)
                        if f.lower().endswith((".jpg",".jpeg",".png"))])
        colors = [EMERALD, VIOLET, AMBER, ROSE, SKY]
        for i, fn in enumerate(files):
            nm  = os.path.splitext(fn)[0]
            init = "".join(x[0].upper() for x in nm.split()[:2]) or "??"
            col = colors[i % len(colors)]
            r = ctk.CTkFrame(self.db_scroll, fg_color=CARD,
                             border_color=BDR, border_width=1, corner_radius=8)
            r.pack(fill="x", pady=2)
            ctk.CTkLabel(r, text=init, width=30, height=30, fg_color=VDIM,
                         corner_radius=15, font=("Georgia",9,"bold"), text_color=col).pack(
                         side="left", padx=(6,6), pady=5)
            inn = ctk.CTkFrame(r, fg_color="transparent")
            inn.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(inn, text=nm, font=("Courier",8,"bold"),
                         text_color=WHITE, anchor="w").pack(anchor="w")
            ctk.CTkLabel(inn, text=f"ID·{i+1:03d}", font=("Courier",6),
                         text_color=MUTED, anchor="w").pack(anchor="w")
            ctk.CTkLabel(r, text="◉", font=("Courier",10),
                         text_color=EMERALD, width=14).pack(side="right", padx=6)

    # ══════════════════════════════════════════════════════════
    #  ANIMATSIYA LOOP  (30ms)
    # ══════════════════════════════════════════════════════════
    def _anim(self):
        dt = 0.03
        self.tick    = (self.tick  + dt*2.8) % 6.2832
        self.scan_y  = (self.scan_y+ dt*0.11) % 1.0
        self.spin_a  = (self.spin_a+ dt*52)   % 360
        self.orb_a   = (self.orb_a + dt*28)   % 360
        self.grid_off= (self.grid_off + 1)     % 40

        for p in self.particles:
            p["x"] = (p["x"] + p["vx"]) % 1.0
            p["y"] = (p["y"] + p["vy"]) % 1.0
            p["a"] = (p["a"] + dt*0.35) % 6.2832

        self.pulse_r = [pr for pr in self.pulse_r if pr["a"] > 0]
        for pr in self.pulse_r:
            pr["r"] += dt*52; pr["a"] = max(0, pr["a"] - dt*0.95)

        if self.scan_active:
            self.scan_prog = min(1.0, self.scan_prog + dt*0.55)
            if self.scan_prog >= 1.0:
                self.scan_active = False; self.scan_prog = 0.0

        for i in range(4):
            self.shimmer[i] = (self.shimmer[i] + dt*(0.8+i*0.15)) % 1.0

        tv = (math.sin(self.tick)+1)/2
        self._consume_queue()
        self._draw_orb(tv)
        self._draw_sys(tv)
        self._draw_radar()
        self._draw_nn()
        self._draw_live_dot(tv)
        self._draw_threat()
        self._draw_scan_bar()
        self.ver_lbl.configure(text_color=lerp_c(MUTED, VIOLET, tv*0.6))
        self.after(30, self._anim)

    # ══════════════════════════════════════════════════════════
    #  KAMERA LOOP  (15ms)
    # ══════════════════════════════════════════════════════════
    def _feed(self):
        ret, frame = self.cap.read()
        if ret:
            frame = cv2.flip(frame, 1)
            self.fcnt += 1
            now = time.time()
            if now - self.fps_t >= 1.0:
                self.fps = self.fcnt; self.fcnt = 0; self.fps_t = now
                self.fps_lbl.configure(text=f"{self.fps} FPS")

            with self.proc_lock: can_proc = not self.proc
            if now - self.last_t > DETECT_EVERY and can_proc:
                self.last_t = now
                with self.proc_lock: self.proc = True
                self.scan_active = True; self.scan_prog = 0.0
                threading.Thread(target=self._worker, args=(frame.copy(),), daemon=True).start()

            self._cv_draw(frame)

            cw = self.vid.winfo_width()  or 900
            ch = self.vid.winfo_height() or 540
            if cw > 10 and ch > 10:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img = Image.fromarray(rgb).resize((cw, ch), Image.LANCZOS)
                itk = ImageTk.PhotoImage(image=img)
                self.vid.itk = itk
                self.vid.delete("all")
                self.vid.create_image(0, 0, anchor="nw", image=itk)
                self._tk_draw(cw, ch)
            self._draw_bar()
        self.after(15, self._feed)

    # ══════════════════════════════════════════════════════════
    #  OPENCV OVERLAYS  (yangi dizayn)
    # ══════════════════════════════════════════════════════════
    def _cv_draw(self, frame):
        h, w = frame.shape[:2]

        # Vignette
        ov = frame.copy()
        cv2.rectangle(ov, (0,0), (w,h), (7,5,17), -1)
        cv2.addWeighted(ov, 0.06, frame, 0.94, 0, frame)

        # Hologram grid  ──────────────────────────────────────
        g = self.grid_off
        for gx in range(g % 40, w, 40):
            cv2.line(frame, (gx,0), (gx,h), (22,10,38), 1)
        for gy in range(g % 40, h, 40):
            cv2.line(frame, (0,gy), (w,gy), (22,10,38), 1)
        ov2 = frame.copy()
        cv2.addWeighted(ov2, 0.06, frame, 0.94, 0, frame)

        # Aurora scan chizig'i  ───────────────────────────────
        sy = int(self.scan_y * h)
        sl = frame.copy()
        cv2.line(sl, (0,sy), (w,sy), (6,214,160), 2)
        for off in [4, 9]:
            for s in [-1, 1]:
                ny = sy + s*off
                if 0 <= ny < h:
                    cv2.line(sl, (0,ny), (w,ny), (4,100,80), 1)
        cv2.addWeighted(sl, 0.13, frame, 0.87, 0, frame)

        # Yuzlar  ─────────────────────────────────────────────
        for tid, tr in self.tracker.tracks.items():
            age = tr["age"]
            if age <= 0: continue
            alpha = min(1.0, age/4.0)

            fx,fy,fw2,fh2 = tr["box"]
            sx = w/1280; sy2 = h/720
            fx=int(fx*sx); fy=int(fy*sy2)
            fw2=int(fw2*sx); fh2=int(fh2*sy2)
            fx2=fx+fw2; fy2=fy+fh2

            cbgr = hex2bgr(tr["col"])
            c_a  = tuple(int(v*alpha) for v in cbgr)
            match  = tr["match"]; status = tr["status"]

            # Burchak chiziqlari (zamonaviy, nuqtali)
            bs = 26 + int(6*abs(math.sin(self.tick+tid*1.2)))
            for px,py,dx,dy in [(fx,fy,1,1),(fx2,fy,-1,1),(fx,fy2,1,-1),(fx2,fy2,-1,-1)]:
                cv2.line(frame, (px,py), (px+dx*bs,py), c_a, 2)
                cv2.line(frame, (px,py), (px,py+dy*bs), c_a, 2)
                cv2.circle(frame, (px,py), 3, c_a, -1)

            # Markaziy animatsiyali kross
            cx2 = fx+fw2//2; cy2 = fy+fh2//2
            span = int(20 + 5*math.sin(self.tick+tid))
            for ds in range(0, span, 6):
                cv2.line(frame, (cx2-span+ds,cy2), (cx2-span+ds+3,cy2), (0,80,70), 1)
                cv2.line(frame, (cx2,cy2-span+ds), (cx2,cy2-span+ds+3), (0,80,70), 1)

            # Facial landmarks  + ulanish chiziqlari
            kps = [
                (int(fx+fw2*.27), int(fy+fh2*.33)),
                (int(fx+fw2*.73), int(fy+fh2*.33)),
                (int(fx+fw2*.50), int(fy+fh2*.54)),
                (int(fx+fw2*.35), int(fy+fh2*.72)),
                (int(fx+fw2*.65), int(fy+fh2*.72)),
            ]
            for i,(kx,ky) in enumerate(kps):
                ph = math.sin(self.tick + i*.7 + tid*.5)
                ro = int(5+3*abs(ph))
                cv2.circle(frame, (kx,ky), 2, c_a, -1)
                cv2.circle(frame, (kx,ky), ro, (0,130,100), 1)
            for a2,b2 in [(0,2),(1,2),(2,3),(2,4),(3,4)]:
                cv2.line(frame, kps[a2], kps[b2], (0,70,55), 1)

            # ID tag  (yangi stil: lateral stripe + alfa fon)
            nm = tr["name"]
            if match >= 55:
                tag = f"  {nm}   {match:.1f}%  "
                ts2 = 0.42
                (tw,_),_ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, ts2, 1)
                tx = max(fx, 2); ty = max(fy-12, 18)
                g_col = (6,214,160) if status=="GRANTED" else (255,77,141)
                cv2.rectangle(frame, (tx-2,ty-18), (tx+tw+2,ty+5), (10,8,22), -1)
                cv2.rectangle(frame, (tx-2,ty-18), (tx+3,ty+5),    g_col,     -1)
                cv2.putText(frame, tag, (tx+6,ty),
                            cv2.FONT_HERSHEY_SIMPLEX, ts2, g_col, 1, cv2.LINE_AA)

        # HUD matn
        n = len([t for t in self.tracker.tracks.values() if t["age"]>0])
        cv2.putText(frame, "AURORA  FACE  ID",   (10,20),
                    cv2.FONT_HERSHEY_SIMPLEX, .38, (157,78,221), 1, cv2.LINE_AA)
        cv2.putText(frame, f"FaceNet  ·  {n} yuz aniqlandi", (10,36),
                    cv2.FONT_HERSHEY_SIMPLEX, .30, (100,60,150), 1, cv2.LINE_AA)
        cv2.putText(frame, time.strftime("%H:%M:%S"), (10,50),
                    cv2.FONT_HERSHEY_SIMPLEX, .28, (80,50,120),  1, cv2.LINE_AA)
        st_txt = "TAYYORLANMOQDA" if n==0 else f"{n} YUZ TOPILDI"
        st_col = (6,214,160) if n>0 else (100,60,150)
        (sw,_),_ = cv2.getTextSize(st_txt, cv2.FONT_HERSHEY_SIMPLEX, .34, 1)
        cv2.putText(frame, st_txt, (w-sw-10,20),
                    cv2.FONT_HERSHEY_SIMPLEX, .34, st_col, 1, cv2.LINE_AA)

    def _tk_draw(self, cw, ch):
        c = self.vid; sz = 30
        # Ikkita qatlam burchak dekor
        for col, off in [(BDR2,0), (VIOLET,2)]:
            o = off
            c.create_line(o+2,o+2+sz, o+2,o+2, o+2+sz,o+2, fill=col, width=1)
            c.create_line(cw-sz-2-o,o+2, cw-2-o,o+2, cw-2-o,o+2+sz, fill=col, width=1)
            c.create_line(o+2,ch-sz-2-o, o+2,ch-2-o, o+2+sz,ch-2-o, fill=col, width=1)
            c.create_line(cw-sz-2-o,ch-2-o, cw-2-o,ch-2-o, cw-2-o,ch-sz-2-o, fill=col, width=1)

        # Scan uchi indikatorlari
        sy = int(self.scan_y*ch)
        c.create_line(2,sy,20,sy, fill=EMERALD, width=2)
        c.create_line(cw-20,sy,cw-2,sy, fill=EMERALD, width=2)
        c.create_oval(17,sy-3,23,sy+3, outline=EMERALD, width=1)
        c.create_oval(cw-23,sy-3,cw-17,sy+3, outline=EMERALD, width=1)

        # Pulse rings
        for pr in self.pulse_r:
            if pr["a"] > 0:
                try:
                    c.create_oval(pr["cx"]-pr["r"], pr["cy"]-pr["r"],
                                  pr["cx"]+pr["r"], pr["cy"]+pr["r"],
                                  outline=pr["col"], width=1)
                except: pass

        # Yulduzcha zarrachalar
        for p in self.particles:
            px = int(p["x"]*cw); py = int(p["y"]*ch)
            bri = (math.sin(p["a"])+1)/2
            if bri > 0.55:
                try: c.create_oval(px-1,py-1,px+1,py+1, fill=VDIM, outline="")
                except: pass

    # ══════════════════════════════════════════════════════════
    #  PANEL CHIZUVLARI
    # ══════════════════════════════════════════════════════════
    def _draw_orb(self, tv):
        c = self.orb_cv; c.delete("all")
        cx, cy = 43, 43; a = self.orb_a

        # Tashqi aylanuvchi qovurg'alar
        for i in range(16):
            a1 = math.radians(a + i*22.5)
            a2 = math.radians(a + i*22.5 + 13)
            c.create_line(cx+38*math.cos(a1), cy+38*math.sin(a1),
                          cx+38*math.cos(a2), cy+38*math.sin(a2), fill=VDIM, width=1)

        # O'rta halqa (teskari)
        for i in range(8):
            a1 = math.radians(-a*1.4 + i*45)
            c.create_line(cx+23*math.cos(a1), cy+23*math.sin(a1),
                          cx+29*math.cos(a1), cy+29*math.sin(a1), fill=VIOLET, width=2)

        # Dash halqa
        c.create_oval(cx-18, cy-18, cx+18, cy+18, outline=EMID, width=1, dash=(3,4))

        # Pulsatsiyalanuvchi yadro
        r_in = int(8+5*tv)
        c.create_oval(cx-r_in, cy-r_in, cx+r_in, cy+r_in, fill=VDIM, outline=VIOLET, width=1)
        r_core = int(4+2*tv)
        c.create_oval(cx-r_core, cy-r_core, cx+r_core, cy+r_core, fill=EMERALD, outline="")

        # 4 yo'nalish strelkasi
        for ang in [0, 90, 180, 270]:
            rad = math.radians(ang + a*0.3)
            c.create_line(cx+29*math.cos(rad), cy+29*math.sin(rad),
                          cx+38*math.cos(rad), cy+38*math.sin(rad), fill=EMERALD, width=2)

    def _draw_sys(self, tv):
        c = self.sys_cv; c.delete("all")
        w = c.winfo_width() or 210
        t2 = time.time()
        bars = [
            ("CPU", int(22+14*abs(math.sin(t2*.6))),  VIOLET),
            ("GPU", int(55+12*abs(math.sin(t2*.4))),  EMERALD),
            ("RAM", 48,                                SKY),
            ("FPS", min(100, int(self.fps/30*100)),   AMBER),
        ]
        for i,(lbl,val,col) in enumerate(bars):
            y = 6+i*22
            c.create_text(4, y+8, text=lbl, fill=MUTED, font=("Courier",7), anchor="w")
            bx, bw = 40, w-88
            c.create_rectangle(bx,y, bx+bw,y+13, fill=CARD, outline=BDR)
            fw = max(2, int(bw*min(val,100)/100))
            c.create_rectangle(bx+1,y+1, bx+fw,y+12, fill=col, outline="")
            if fw > 4:
                c.create_rectangle(bx+fw-3,y+1, bx+fw,y+12, fill=WHITE, outline="")
            c.create_text(bx+bw+4, y+6, text=f"{val}%", fill=col, font=("Courier",7), anchor="w")

    def _draw_radar(self):
        c = self.radar_cv; c.delete("all")
        w = c.winfo_width() or 280; h = 134
        cx, cy, rr = w//2, h//2-2, 54

        # Halqalar
        for r2,col in [(rr,BDR2),(int(rr*.65),BDR),(int(rr*.33),BDR)]:
            c.create_oval(cx-r2,cy-r2,cx+r2,cy+r2, outline=col, width=1)
        c.create_line(cx-rr,cy, cx+rr,cy, fill=BDR, width=1)
        c.create_line(cx,cy-rr, cx,cy+rr, fill=BDR, width=1)

        # Sweep glow
        a = self.spin_a
        for i in range(0, 36, 1):
            ang = math.radians(a - i)
            fade = max(0, 1 - i/35)
            sw_col = lerp_c(BDR, EMID, fade)
            r_s = int(rr*(1-i/60))
            if r_s > 6:
                x2 = cx+r_s*math.cos(ang); y2 = cy+r_s*math.sin(ang)
                c.create_line(cx, cy, x2, y2, fill=sw_col, width=1)

        # Aylanuvchi qo'l
        for i, col2 in enumerate([EMERALD, EMID, BDR, BDR]):
            ang = math.radians(a - i*20)
            lw = 2 if i==0 else 1
            c.create_line(cx, cy, cx+rr*math.cos(ang), cy+rr*math.sin(ang), fill=col2, width=lw)

        # Markaz
        c.create_oval(cx-4,cy-4,cx+4,cy+4, fill=VIOLET, outline=EMERALD, width=1)

        # Topilgan yuzlar
        tracks = [(tid,tr) for tid,tr in self.tracker.tracks.items() if tr["age"]>0]
        for i,(tid,tr) in enumerate(tracks):
            ang3 = math.radians(self.spin_a + i*(360/max(len(tracks),1)) + 40)
            dist = 0.38 + .22*(i%2)
            bx = cx + rr*dist*math.cos(ang3)
            by = cy + rr*dist*math.sin(ang3)
            pr = int(5+2*abs(math.sin(self.tick+i)))
            c.create_oval(bx-pr,by-pr,bx+pr,by+pr, fill=tr["col"], outline="")
            c.create_text(bx, by-pr-9, text=tr["name"][:5], fill=tr["col"], font=("Courier",6))

    def _draw_nn(self):
        c = self.nn_cv; c.delete("all")
        w = c.winfo_width() or 280
        rows = [
            ("DETECT", 98, VIOLET),
            ("ALIGN",  93, EMERALD),
            ("EMBED",  89, AMBER),
            ("MATCH",  91, SKY),
        ]
        for i,(lbl,pct,col) in enumerate(rows):
            y = 4+i*22
            c.create_text(4, y+7, text=lbl, fill=MUTED, font=("Courier",7), anchor="w")
            bx, bw = 58, w-106
            c.create_rectangle(bx,y, bx+bw,y+13, fill=CARD, outline=BDR)
            fw = int(bw*pct/100)
            c.create_rectangle(bx,y, bx+fw,y+13, fill=col, outline="")
            # Shimmer effekti
            sp = int(bx + fw*self.shimmer[i])
            w2 = 5
            c.create_rectangle(max(bx,sp-w2),y, min(bx+fw,sp+w2),y+13, fill=WHITE, outline="")
            c.create_text(bx+bw+4, y+6, text=f"{pct}%", fill=col, font=("Courier",7), anchor="w")

    def _draw_live_dot(self, tv):
        c = self.dot_cv; c.delete("all")
        r = int(4+2*tv)
        c.create_oval(10-r,10-r,10+r,10+r, fill=EMERALD, outline="")
        c.create_oval(10-r-4,10-r-4,10+r+4,10+r+4, outline=lerp_c(EMERALD, EMID, tv), width=1)

    def _draw_threat(self):
        """Yangilik: 5 bosqichli xavf darajasi indikatori"""
        c = self.threat_cv; c.delete("all")
        w = c.winfo_width() or 210
        n = len([t for t in self.tracker.tracks.values() if t["age"]>0])
        unknown = sum(1 for t in self.tracker.tracks.values()
                      if t["age"]>0 and t["name"]=="UNKNOWN")
        level = min(5, unknown*2 + (1 if n>2 else 0))
        bw = (w - 10) // 5
        colors = [EMID, EMERALD, AMBER, AMBER, ROSE, ROSE]
        labels = ["XAVFSIZ","PAST","O'RTA","YUQORI","KRITIK","FAVQULODDA"]
        for i in range(5):
            x = 5 + i*(bw+2)
            col = colors[i] if i < level else BDR
            c.create_rectangle(x, 3, x+bw, 17, fill=col, outline="")
        txt = labels[min(level, 5)]
        txt_col = colors[min(level,5)]
        c.create_text(w//2, 10, text=txt, fill=txt_col, font=("Courier",7,"bold"), anchor="center")

    def _draw_scan_bar(self):
        """Yangilik: biometrik skanerlash progress"""
        c = self.scan_cv; c.delete("all")
        w = c.winfo_width() or 900
        c.create_rectangle(0,0,w,7, fill=BDR, outline="")
        if self.scan_active and self.scan_prog > 0:
            fw = int(w * self.scan_prog)
            col = lerp_c(VIOLET, EMERALD, self.scan_prog)
            c.create_rectangle(0,0,fw,7, fill=col, outline="")
            if fw > 4:
                c.create_rectangle(fw-3,0,fw,7, fill=WHITE, outline="")

    def _draw_bar(self):
        tracks = [tr for tr in self.tracker.tracks.values() if tr["age"]>0]
        if not tracks:
            self.conf_lbl.configure(text="ISHONCH: 0.0%"); return
        avg = sum(t["match"] for t in tracks)/len(tracks)
        col = EMERALD if avg>65 else VIOLET if avg>40 else ROSE
        self.conf_lbl.configure(text=f"ISHONCH: {avg:.1f}%", text_color=col)

    # ══════════════════════════════════════════════════════════
    #  KARTOCHKALAR
    # ══════════════════════════════════════════════════════════
    def _update_cards(self):
        live = {tid:tr for tid,tr in self.tracker.tracks.items() if tr["age"]>0}
        self.cnt_lbl.configure(text=str(len(live)), text_color=(EMERALD if live else MUTED))

        for tid in list(self.det_cards):
            if tid not in live:
                try: self.det_cards[tid].destroy()
                except: pass
                del self.det_cards[tid]

        for tid, tr in live.items():
            col=tr["col"]; nm=tr["name"]; match=tr["match"]; st=tr["status"]
            granted = st=="GRANTED"
            st_col = EMERALD if granted else ROSE
            st_txt = "✓  TASDIQLANDI" if granted else "✗  RAD ETILDI"

            if tid not in self.det_cards:
                card = ctk.CTkFrame(self.card_frame, fg_color=CARD2,
                                    border_color=col, border_width=1, corner_radius=12)
                card.pack(fill="x", pady=4)
                self.det_cards[tid] = card

                hf = ctk.CTkFrame(card, fg_color="transparent")
                hf.pack(fill="x", padx=10, pady=(8,4))
                init = nm[:2] if nm!="UNKNOWN" else "??"
                ctk.CTkLabel(hf, text=init, width=38, height=38, fg_color=VDIM,
                             corner_radius=19, font=("Georgia",11,"bold"),
                             text_color=col).pack(side="left", padx=(0,8))
                info = ctk.CTkFrame(hf, fg_color="transparent")
                info.pack(side="left", fill="x", expand=True)
                ctk.CTkLabel(info, text=nm, font=("Courier",10,"bold"),
                             text_color=col, anchor="w").pack(anchor="w")
                ctk.CTkLabel(info, text=st_txt, font=("Courier",8),
                             text_color=st_col, anchor="w").pack(anchor="w")

                pb = ctk.CTkProgressBar(card, height=5, corner_radius=3,
                                        progress_color=(EMERALD if match>60 else ROSE),
                                        fg_color=BDR)
                pb.set(match/100); pb.pack(fill="x", padx=10, pady=(2,2))

                sf = ctk.CTkFrame(card, fg_color="transparent")
                sf.pack(fill="x", padx=10, pady=(0,8))
                for lbl2, val in [("ISHONCH",f"{match:.1f}%"),("ID",f"#{tid:03d}"),("STATUS",st[:7])]:
                    bf2 = ctk.CTkFrame(sf, fg_color=CARD, corner_radius=5,
                                       border_color=BDR, border_width=1)
                    bf2.pack(side="left", padx=(0,4))
                    ctk.CTkLabel(bf2, text=lbl2, font=("Courier",6), text_color=MUTED).pack(padx=6,pady=(2,0))
                    ctk.CTkLabel(bf2, text=val,  font=("Courier",8,"bold"), text_color=col).pack(padx=6,pady=(0,2))
            else:
                card = self.det_cards[tid]
                try:
                    ch2 = card.winfo_children()
                    if ch2:
                        hf = ch2[0]; hfc = hf.winfo_children()
                        if len(hfc) >= 2:
                            hfc[0].configure(text=nm[:2] if nm!="UNKNOWN" else "??", text_color=col)
                            ic = hfc[1].winfo_children()
                            if len(ic) >= 2:
                                ic[0].configure(text=nm, text_color=col)
                                ic[1].configure(text=st_txt, text_color=st_col)
                    if len(ch2) >= 2:
                        ch2[1].set(match/100)
                        ch2[1].configure(progress_color=(EMERALD if match>60 else ROSE))
                except: pass

    # ══════════════════════════════════════════════════════════
    #  RECOGNITION WORKER
    # ══════════════════════════════════════════════════════════
    def _worker(self, frame):
        try:
            faces = DeepFace.extract_faces(
                img_path=frame, detector_backend="opencv",
                enforce_detection=False, align=True)

            confident = [(f["facial_area"], f.get("confidence",0))
                         for f in faces if f.get("confidence",0) > 0.5]

            if not confident:
                try: self.rq.put_nowait([])
                except queue.Full: pass
                self.status_lbl.configure(text="◈ YUZ TOPILMADI", text_color=MUTED)
                return

            dets = []; seen_names = {}

            for fa, conf in confident:
                x,y,fw,fh = fa["x"],fa["y"],fa["w"],fa["h"]
                pad = 14
                x1=max(0,x-pad); y1=max(0,y-pad)
                x2=min(frame.shape[1],x+fw+pad)
                y2=min(frame.shape[0],y+fh+pad)
                crop = frame[y1:y2, x1:x2]
                if crop.size == 0: continue

                try:
                    res = DeepFace.find(img_path=crop, db_path=DB_PATH,
                                        model_name="Facenet",
                                        enforce_detection=False, silent=True)
                    if res and len(res[0]) > 0:
                        best = res[0].iloc[0]
                        fn = os.path.basename(best["identity"])
                        nm = os.path.splitext(fn)[0].upper()
                        nm = re.sub(r'\s*\(\d+\)\s*$', '', nm).strip()
                        match = round((1-best["distance"])*100, 1)
                        st = "GRANTED" if match > 58 else "DENIED"
                    else:
                        nm="UNKNOWN"; match=0.0; st="DENIED"
                except:
                    nm="UNKNOWN"; match=0.0; st="DENIED"

                if nm != "UNKNOWN" and nm in seen_names:
                    prev_idx, prev_match = seen_names[nm]
                    if match > prev_match:
                        dets[prev_idx] = ((x,y,fw,fh), nm, match, st)
                        seen_names[nm] = (prev_idx, match)
                    continue

                if nm != "UNKNOWN": seen_names[nm] = (len(dets), match)
                dets.append(((x,y,fw,fh), nm, match, st))

                ts = time.strftime("%H:%M:%S")
                icon = "✓" if st=="GRANTED" else "✗"
                self.log_buf.insert(0, f"[{ts}] {icon} {nm}  {match:.1f}%")

            self.log_buf = self.log_buf[:80]
            try: self.rq.put_nowait(dets)
            except queue.Full: pass

            nf = len([d for d in dets if d[1]!="UNKNOWN"])
            self.status_lbl.configure(
                text=f"◉ {nf} YUZ ANIQLANDI" if nf else "◈ NOMAʼLUM YUZ",
                text_color=EMERALD if nf else AMBER)

        except:
            try: self.rq.put_nowait([])
            except: pass
        finally:
            with self.proc_lock: self.proc = False

    def _consume_queue(self):
        try:
            while True:
                dets = self.rq.get_nowait()
                self.tracker.update(dets)
                self._update_cards()
                self.log_box.configure(state="normal")
                self.log_box.delete("0.0","end")
                self.log_box.insert("end", "\n".join(self.log_buf))
                self.log_box.configure(state="disabled")
        except queue.Empty:
            pass

    def _clock(self):
        self.clk_lbl.configure(text=time.strftime("%H:%M:%S"))
        self.after(1000, self._clock)

    def on_close(self):
        self.cap.release(); self.destroy()

# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = AuroraApp()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()
