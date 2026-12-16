"""
PHANTOM GRID  v1.0
Military / CRT Terminal uslubi — AURORA dan TAMOMAN BOSHQA
Rang: Qizil / Qora / Rasm-yashil  (monochrome terminal hacker)
Yangiliklar:
  - CRT scanline overlay (kamera ustida)
  - Phosphor glow effekti
  - ASCII art header
  - Matrix rain sidebar
  - Hexadecimal ID panel
  - Glitch text animatsiyasi
  - Tactical HUD crosshair
  - Signal strength bars
  - Boot sequence animatsiyasi
"""

import customtkinter as ctk
import cv2
from PIL import Image, ImageTk
from deepface import DeepFace
import threading, queue, os, time, math, random, re

ctk.set_appearance_mode("dark")
DB_PATH      = "database"
DETECT_EVERY = 2.0

# ── PHANTOM RANGLAR (to'liq boshqa palette) ─────────────────
BG    = "#020202"
BG2   = "#050505"
CARD  = "#0a0a0a"
CARD2 = "#0f0f0f"
BDR   = "#1a0000"
BDR2  = "#330000"

RED     = "#ff0000"
REDGLOW = "#cc0000"
REDDIM  = "#660000"
REDDARK = "#220000"
GREEN   = "#00ff41"   # Matrix yashil
GREENDIM= "#006600"
AMBER2  = "#ff8c00"
CYAN2   = "#00ffff"
WHITE2  = "#cccccc"
MUTED2  = "#444444"
GRAY    = "#1a1a1a"

TRACK_COLORS = [RED, GREEN, AMBER2, CYAN2, "#ff4444", "#44ff44", "#ffaa00"]

def hex2bgr(h):
    h = h.lstrip("#")
    return int(h[4:], 16), int(h[2:4], 16), int(h[:2], 16)

def lerp_c(h1, h2, t):
    def p(h):
        h = h.lstrip("#")
        return int(h[:2],16), int(h[2:4],16), int(h[4:],16)
    r1,g1,b1=p(h1); r2,g2,b2=p(h2)
    return f"#{int(r1+(r2-r1)*t):02x}{int(g1+(g2-g1)*t):02x}{int(b1+(b2-b1)*t):02x}"

# ── TRACKER ───────────────────────────────────────────────────
class Tracker:
    def __init__(self):
        self.tracks={}; self.nid=0; self.max_age=8

    def _iou(self, a, b):
        ax,ay,aw,ah=a; bx,by,bw,bh=b
        ix=max(0,min(ax+aw,bx+bw)-max(ax,bx))
        iy=max(0,min(ay+ah,by+bh)-max(ay,by))
        inter=ix*iy; union=aw*ah+bw*bh-inter
        return inter/union if union>0 else 0

    def _cdist(self, a, b):
        ax,ay,aw,ah=a; bx,by,bw,bh=b
        return math.hypot(ax+aw/2-bx-bw/2, ay+ah/2-by-bh/2)

    def update(self, dets):
        new={}; used=set()
        for box,name,match,status in dets:
            best_id=None; best_sc=0.12
            for tid,tr in self.tracks.items():
                if tid in used: continue
                iou=self._iou(box,tr["box"])
                w_avg=(box[2]+tr["box"][2])/2
                cn=max(0,1-self._cdist(box,tr["box"])/(w_avg*2.5))
                sc=iou*0.65+cn*0.35
                if sc>best_sc: best_id=tid; best_sc=sc
            if best_id is None: best_id=self.nid; self.nid+=1
            used.add(best_id)
            col=self.tracks.get(best_id,{}).get("col",TRACK_COLORS[best_id%len(TRACK_COLORS)])
            new[best_id]={"box":box,"name":name,"match":match,
                          "status":status,"age":self.max_age,"col":col}
        for tid,tr in self.tracks.items():
            if tid not in new:
                tr["age"]-=1
                if tr["age"]>0: new[tid]=tr
        self.tracks=new
        return self.tracks

# ── ASOSIY ILOVA ──────────────────────────────────────────────
class PhantomApp(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("PHANTOM GRID  ·  BIOMETRIC SURVEILLANCE SYSTEM  v1.0")
        self.geometry("1680x940")
        self.configure(fg_color=BG)
        self.resizable(True, True)

        # Kamera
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

        self.tick        = 0.0
        self.scan_y      = 0.0
        self.spin_a      = 0.0
        self.matrix_cols = []
        self.glitch_t    = 0.0
        self.glitch_active = False
        self.signal_bars = [random.random() for _ in range(8)]
        self.boot_done   = False
        self.boot_step   = 0
        self.crt_offset  = 0
        self.hex_counter = 0

        self.fcnt=0; self.fps=0; self.fps_t=time.time()

        self._ui()
        self._init_matrix()
        self._load_db()
        self._boot_sequence()

    def _init_matrix(self):
        """Matrix rain uchun ustunlar"""
        self.matrix_cols = []
        for i in range(20):
            self.matrix_cols.append({
                "x": i,
                "y": random.randint(0, 30),
                "speed": random.uniform(0.3, 1.2),
                "chars": [random.choice("0123456789ABCDEF") for _ in range(20)]
            })

    def _ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ── CHAP PANEL: MATRIX SIDEBAR ────────────────────────
        lp = ctk.CTkFrame(self, width=220, fg_color=BG2,
                          border_color=REDDIM, border_width=1, corner_radius=0)
        lp.grid(row=0, column=0, sticky="nsew", padx=(4,0), pady=4)
        lp.grid_propagate(False)

        # ASCII header
        ascii_art = "██████╗ ██╗  ██╗\n██╔══██╗╚██╗██╔╝\n██████╔╝ ╚███╔╝ \n██╔═══╝  ██╔██╗ \n██║     ██╔╝ ██╗\n╚═╝     ╚═╝  ╚═╝"
        ctk.CTkLabel(lp, text=ascii_art,
                     font=("Courier", 7, "bold"), text_color=RED,
                     justify="left").pack(pady=(8,2), padx=6, anchor="w")

        ctk.CTkLabel(lp, text="PHANTOM GRID v1.0",
                     font=("Courier", 8, "bold"), text_color=REDGLOW).pack()
        ctk.CTkLabel(lp, text="BIOMETRIC SURVEILLANCE",
                     font=("Courier", 6), text_color=REDDIM).pack(pady=(0,6))

        # Separator
        self._sep(lp)

        # Signal strength
        sig_f = ctk.CTkFrame(lp, fg_color=CARD, border_color=REDDIM,
                             border_width=1, corner_radius=0)
        sig_f.pack(fill="x", padx=8, pady=4)
        ctk.CTkLabel(sig_f, text="[SIGNAL STRENGTH]",
                     font=("Courier", 6), text_color=REDDIM).pack(anchor="w", padx=6, pady=(4,2))
        self.sig_cv = ctk.CTkCanvas(sig_f, height=28, bg=CARD, highlightthickness=0)
        self.sig_cv.pack(fill="x", padx=6, pady=(0,6))

        # Target counter
        tc = ctk.CTkFrame(lp, fg_color=REDDARK, border_color=RED,
                          border_width=1, corner_radius=0)
        tc.pack(fill="x", padx=8, pady=4)
        ctk.CTkLabel(tc, text="TARGETS DETECTED",
                     font=("Courier", 6), text_color=REDDIM).pack(pady=(4,0))
        self.cnt_lbl = ctk.CTkLabel(tc, text="00",
                                    font=("Courier", 36, "bold"), text_color=RED)
        self.cnt_lbl.pack(pady=(0,4))

        self._sep(lp)

        # Matrix rain canvas
        ctk.CTkLabel(lp, text="[NEURAL NET FEED]",
                     font=("Courier", 6), text_color=REDDIM).pack(anchor="w", padx=8, pady=(4,2))
        self.matrix_cv = ctk.CTkCanvas(lp, height=120, bg=BG2, highlightthickness=0)
        self.matrix_cv.pack(fill="x", padx=6, pady=(0,4))

        self._sep(lp)

        # DB list
        ctk.CTkLabel(lp, text="[DATABASE REGISTRY]",
                     font=("Courier", 6), text_color=REDDIM).pack(anchor="w", padx=8, pady=(4,2))
        self.db_scroll = ctk.CTkScrollableFrame(lp, fg_color="transparent",
                                                scrollbar_button_color=REDDIM,
                                                scrollbar_button_hover_color=RED)
        self.db_scroll.pack(fill="both", expand=True, padx=6, pady=2)

        self._sep(lp)

        # Hex counter
        self.hex_lbl = ctk.CTkLabel(lp, text="0x00000000",
                                    font=("Courier", 9, "bold"), text_color=GREENDIM)
        self.hex_lbl.pack(pady=(2,4))
        ctk.CTkLabel(lp, text="MEM ADDR · PHANTOM CORE",
                     font=("Courier", 5), text_color=MUTED2).pack(pady=(0,4))

        # ── MARKAZ: KAMERA ────────────────────────────────────
        cf2 = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        cf2.grid(row=0, column=1, sticky="nsew", padx=4, pady=4)
        cf2.grid_rowconfigure(1, weight=1)
        cf2.grid_columnconfigure(0, weight=1)

        # Boot/status header
        hdr = ctk.CTkFrame(cf2, fg_color=CARD, border_color=RED,
                           border_width=1, corner_radius=0, height=32)
        hdr.grid(row=0, column=0, sticky="ew", pady=(0,2))
        hdr.grid_propagate(False)
        hdr.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(hdr, text="▶ LIVE FEED",
                     font=("Courier", 8, "bold"), text_color=RED).grid(row=0,column=0,padx=10,pady=6)
        self.boot_lbl = ctk.CTkLabel(hdr, text="INITIALIZING...",
                                     font=("Courier", 8), text_color=AMBER2)
        self.boot_lbl.grid(row=0, column=1, padx=10)
        self.status_lbl = ctk.CTkLabel(hdr, text="",
                                       font=("Courier", 8), text_color=GREEN)
        self.status_lbl.grid(row=0, column=2, sticky="w", padx=4)
        self.fps_lbl = ctk.CTkLabel(hdr, text="0 FPS",
                                    font=("Courier", 8), text_color=MUTED2)
        self.fps_lbl.grid(row=0, column=3, padx=4)
        self.clk_lbl = ctk.CTkLabel(hdr, text="00:00:00",
                                    font=("Courier", 10, "bold"), text_color=RED)
        self.clk_lbl.grid(row=0, column=4, padx=(4,10))

        # Video canvas
        vid_wrap = ctk.CTkFrame(cf2, fg_color=BG, border_color=RED,
                                border_width=1, corner_radius=0)
        vid_wrap.grid(row=1, column=0, sticky="nsew")
        vid_wrap.grid_rowconfigure(0, weight=1)
        vid_wrap.grid_columnconfigure(0, weight=1)

        self.vid = ctk.CTkCanvas(vid_wrap, bg="#010000", highlightthickness=0, cursor="crosshair")
        self.vid.grid(row=0, column=0, sticky="nsew", padx=1, pady=1)

        # Bottom status bar
        sb = ctk.CTkFrame(cf2, fg_color=CARD, border_color=REDDIM,
                          border_width=1, corner_radius=0, height=36)
        sb.grid(row=2, column=0, sticky="ew", pady=(2,0))
        sb.grid_propagate(False)
        sb.grid_columnconfigure(2, weight=1)

        self.dot_cv = ctk.CTkCanvas(sb, width=16, height=16, bg=CARD, highlightthickness=0)
        self.dot_cv.grid(row=0, column=0, padx=(10,4), pady=10)
        ctk.CTkLabel(sb, text="SYSTEM ONLINE",
                     font=("Courier", 7), text_color=GREENDIM).grid(row=0,column=1,sticky="w")
        self.conf_lbl = ctk.CTkLabel(sb, text="CONFIDENCE: --.--%",
                                     font=("Courier", 8, "bold"), text_color=RED, width=160)
        self.conf_lbl.grid(row=0, column=2, sticky="w", padx=10)
        self.threat_lbl = ctk.CTkLabel(sb, text="THREAT: LOW",
                                       font=("Courier", 7), text_color=GREEN, width=120)
        self.threat_lbl.grid(row=0, column=3, padx=4)
        ctk.CTkLabel(sb, text="PHANTOM GRID © 2025",
                     font=("Courier", 6), text_color=MUTED2).grid(row=0,column=4,padx=(4,10))

        # ── O'NG PANEL: TACTICAL ──────────────────────────────
        rp = ctk.CTkFrame(self, width=290, fg_color=BG2,
                          border_color=REDDIM, border_width=1, corner_radius=0)
        rp.grid(row=0, column=2, sticky="nsew", padx=(0,4), pady=4)
        rp.grid_propagate(False)

        ctk.CTkLabel(rp, text="[IDENTIFIED TARGETS]",
                     font=("Courier", 7, "bold"), text_color=RED).pack(
                     anchor="w", padx=10, pady=(10,4))

        self.card_frame = ctk.CTkScrollableFrame(rp, fg_color="transparent",
                                                 scrollbar_button_color=REDDIM,
                                                 scrollbar_button_hover_color=RED, height=280)
        self.card_frame.pack(fill="x", padx=8, pady=4)
        self.det_cards = {}

        self._sep(rp)

        # Tactical radar
        ctk.CTkLabel(rp, text="[TACTICAL RADAR]",
                     font=("Courier", 7), text_color=REDDIM).pack(anchor="w", padx=10, pady=(4,2))
        self.radar_cv = ctk.CTkCanvas(rp, height=130, bg=BG2, highlightthickness=0)
        self.radar_cv.pack(fill="x", padx=8, pady=(0,4))

        self._sep(rp)

        # System vitals
        ctk.CTkLabel(rp, text="[SYSTEM VITALS]",
                     font=("Courier", 7), text_color=REDDIM).pack(anchor="w", padx=10, pady=(4,2))
        self.sys_cv = ctk.CTkCanvas(rp, height=80, bg=BG2, highlightthickness=0)
        self.sys_cv.pack(fill="x", padx=8, pady=(0,4))

        self._sep(rp)

        # Activity log
        ctk.CTkLabel(rp, text="[ACTIVITY LOG]",
                     font=("Courier", 7), text_color=REDDIM).pack(anchor="w", padx=10, pady=(4,2))
        self.log_box = ctk.CTkTextbox(rp, fg_color=CARD, border_color=REDDIM, border_width=1,
                                      text_color=GREEN, font=("Courier", 7),
                                      corner_radius=0, activate_scrollbars=False)
        self.log_box.pack(fill="both", expand=True, padx=8, pady=(0,10))
        self.log_box.configure(state="disabled")

    def _sep(self, p):
        ctk.CTkFrame(p, height=1, fg_color=REDDIM).pack(fill="x", padx=6, pady=3)

    # ══════════════════════════════════════════════════════════
    #  BOOT SEQUENCE
    # ══════════════════════════════════════════════════════════
    def _boot_sequence(self):
        boot_msgs = [
            ("PHANTOM GRID KERNEL LOADING...", AMBER2, 300),
            ("NEURAL NETWORK INITIALIZED [OK]", GREEN, 400),
            ("DATABASE CONNECTED [OK]", GREEN, 350),
            ("CAMERA FEED ACTIVE [OK]", GREEN, 300),
            ("FACENET MODEL READY [OK]", GREEN, 400),
            ("SYSTEM READY. AWAITING TARGETS...", RED, 200),
        ]
        def show_next(idx):
            if idx < len(boot_msgs):
                msg, col, delay = boot_msgs[idx]
                self.boot_lbl.configure(text=msg, text_color=col)
                self._log(msg)
                self.after(delay, lambda: show_next(idx+1))
            else:
                self.boot_done = True
                self._anim()
                self._feed()
                self.after(500, self._clock)
        show_next(0)

    # ══════════════════════════════════════════════════════════
    #  DB LOAD
    # ══════════════════════════════════════════════════════════
    def _load_db(self):
        for w in self.db_scroll.winfo_children(): w.destroy()
        if not os.path.exists(DB_PATH): os.makedirs(DB_PATH)
        files = sorted([f for f in os.listdir(DB_PATH)
                        if f.lower().endswith((".jpg",".jpeg",".png"))])
        for i, fn in enumerate(files):
            nm  = os.path.splitext(fn)[0]
            hex_id = f"0x{(i*0x1A3F + 0xDEAD) & 0xFFFF:04X}"
            r = ctk.CTkFrame(self.db_scroll, fg_color=CARD,
                             border_color=REDDIM, border_width=1, corner_radius=0)
            r.pack(fill="x", pady=1)
            ctk.CTkLabel(r, text=f"{hex_id}", width=52, height=24, fg_color=REDDARK,
                         corner_radius=0, font=("Courier", 6, "bold"), text_color=RED).pack(
                         side="left", padx=(4,4), pady=3)
            inn = ctk.CTkFrame(r, fg_color="transparent")
            inn.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(inn, text=nm[:18], font=("Courier", 7, "bold"),
                         text_color=WHITE2, anchor="w").pack(anchor="w")
            ctk.CTkLabel(inn, text=f"REC·{i+1:03d} | ENROLLED",
                         font=("Courier", 5), text_color=GREENDIM, anchor="w").pack(anchor="w")
            ctk.CTkLabel(r, text="●", font=("Courier", 8),
                         text_color=GREEN, width=12).pack(side="right", padx=4)

    # ══════════════════════════════════════════════════════════
    #  ANIMATSIYA (30ms)
    # ══════════════════════════════════════════════════════════
    def _anim(self):
        dt = 0.03
        self.tick   = (self.tick  + dt*3.0) % 6.2832
        self.scan_y = (self.scan_y + dt*0.08) % 1.0
        self.spin_a = (self.spin_a + dt*45) % 360
        self.crt_offset = (self.crt_offset + 1) % 4
        self.hex_counter = (self.hex_counter + 0x1337) & 0xFFFFFFFF
        self.hex_lbl.configure(text=f"0x{self.hex_counter:08X}")

        # Matrix rain update
        for col in self.matrix_cols:
            col["y"] = (col["y"] + col["speed"]) % 32
            if random.random() < 0.05:
                col["chars"][int(col["y"]) % 20] = random.choice("0123456789ABCDEF")

        # Signal bars flutter
        for i in range(len(self.signal_bars)):
            self.signal_bars[i] = max(0.1, min(1.0,
                self.signal_bars[i] + (random.random()-0.5)*0.15))

        # Glitch
        self.glitch_t -= dt
        if self.glitch_t <= 0:
            self.glitch_active = random.random() < 0.12
            self.glitch_t = random.uniform(0.1, 0.8)

        self._consume_queue()
        self._draw_matrix()
        self._draw_radar()
        self._draw_sys()
        self._draw_signal()
        self._draw_live_dot()
        self.after(30, self._anim)

    # ══════════════════════════════════════════════════════════
    #  KAMERA LOOP (15ms)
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
                threading.Thread(target=self._worker, args=(frame.copy(),), daemon=True).start()

            self._cv_draw(frame)

            cw = self.vid.winfo_width()  or 880
            ch = self.vid.winfo_height() or 520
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
    #  OPENCV OVERLAYS — CRT TERMINAL STYLE
    # ══════════════════════════════════════════════════════════
    def _cv_draw(self, frame):
        h, w = frame.shape[:2]

        # Qizil tint overlay
        red_ov = frame.copy()
        red_ov[:,:,0] = 0   # B
        red_ov[:,:,1] = 0   # G
        cv2.addWeighted(red_ov, 0.06, frame, 0.94, 0, frame)

        # CRT scanlines (har 2 pikselda bir qora chiziq)
        for y in range(self.crt_offset, h, 4):
            frame[y,:] = (frame[y,:] * 0.55).astype(frame.dtype)

        # Vignette (burchaklar qorayadi)
        vy = frame.shape[0]; vx = frame.shape[1]
        vg = frame.copy()
        for i,strength in [(30, 0.5),(60,0.25),(90,0.12)]:
            cv2.rectangle(vg,(i,i),(vx-i,vy-i),(0,0,0),-1)
        cv2.addWeighted(vg, 0.08, frame, 0.92, 0, frame)

        # Tactical scan line (yashil)
        sy = int(self.scan_y * h)
        for sy2, alpha in [(sy, 0.4), (sy-2, 0.2), (sy+2, 0.2)]:
            if 0 <= sy2 < h:
                sl = frame.copy()
                cv2.line(sl, (0,sy2), (w,sy2), (0,255,65), 2 if sy2==sy else 1)
                cv2.addWeighted(sl, alpha, frame, 1-alpha, 0, frame)

        # Yuzlar chizish
        for tid, tr in self.tracker.tracks.items():
            age = tr["age"]
            if age <= 0: continue
            alpha = min(1.0, age/3.0)

            fx,fy,fw2,fh2 = tr["box"]
            sx = w/1280; sy3 = h/720
            fx=int(fx*sx); fy=int(fy*sy3)
            fw2=int(fw2*sx); fh2=int(fh2*sy3)
            fx2=fx+fw2; fy2=fy+fh2

            match = tr["match"]; status = tr["status"]
            # Qizil = UNKNOWN, Yashil = GRANTED
            if status == "GRANTED":
                cbgr = (0, 255, 65)
                cbgr_dim = (0, 100, 25)
            else:
                cbgr = (0, 0, 255) if match > 0 else (0, 80, 200)
                cbgr_dim = (0, 0, 80)

            # Taktik burchak chiziqlari (to'g'ri burchak)
            bs = 22
            for px,py,dx,dy in [(fx,fy,1,1),(fx2,fy,-1,1),(fx,fy2,1,-1),(fx2,fy2,-1,-1)]:
                cv2.line(frame,(px,py),(px+dx*bs,py), cbgr, 2)
                cv2.line(frame,(px,py),(px,py+dy*bs), cbgr, 2)

            # Ichki kichik to'rtburchak (taktik target box)
            mx = (fx+fx2)//2; my = (fy+fy2)//2
            inner = 12
            cv2.rectangle(frame,(mx-inner,my-inner),(mx+inner,my+inner), cbgr_dim, 1)

            # Markaziy crosshair
            cv2.line(frame,(mx-18,my),(mx-6,my), cbgr, 1)
            cv2.line(frame,(mx+6,my),(mx+18,my), cbgr, 1)
            cv2.line(frame,(mx,my-18),(mx,my-6), cbgr, 1)
            cv2.line(frame,(mx,my+6),(mx,my+18), cbgr, 1)
            cv2.circle(frame,(mx,my), 3, cbgr, 1)

            # Biometrik nuqtalar (yuzning asosiy nuqtalari)
            kps = [
                (int(fx+fw2*.27), int(fy+fh2*.33)),
                (int(fx+fw2*.73), int(fy+fh2*.33)),
                (int(fx+fw2*.50), int(fy+fh2*.54)),
                (int(fx+fw2*.35), int(fy+fh2*.72)),
                (int(fx+fw2*.65), int(fy+fh2*.72)),
            ]
            for kx,ky in kps:
                cv2.circle(frame,(kx,ky), 2, cbgr, -1)
                cv2.circle(frame,(kx,ky), 5, cbgr_dim, 1)
            for a2,b2 in [(0,2),(1,2),(2,3),(2,4)]:
                cv2.line(frame,kps[a2],kps[b2],cbgr_dim,1)

            # ID tag — terminal style
            nm = tr["name"]
            if match >= 55:
                ts2 = 0.38
                tag_line1 = f"TARGET: {nm}"
                tag_line2 = f"MATCH: {match:.1f}%  |  {status}"
                (tw,_),_ = cv2.getTextSize(tag_line1, cv2.FONT_HERSHEY_SIMPLEX, ts2, 1)
                tx = max(fx, 2); ty = max(fy-30, 28)
                col_txt = (0,255,65) if status=="GRANTED" else (50,50,255)
                cv2.rectangle(frame,(tx,ty-20),(tx+tw+10,ty+8),(5,0,0),-1)
                cv2.rectangle(frame,(tx,ty-20),(tx+tw+10,ty+8),cbgr_dim,1)
                cv2.putText(frame, tag_line1,(tx+4,ty-6),
                            cv2.FONT_HERSHEY_SIMPLEX, ts2, col_txt, 1, cv2.LINE_AA)
                cv2.putText(frame, tag_line2,(tx+4,ty+6),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.28, col_txt, 1, cv2.LINE_AA)

        # HUD — top left
        n = len([t for t in self.tracker.tracks.values() if t["age"]>0])
        cv2.putText(frame,"PHANTOM GRID",(8,18),
                    cv2.FONT_HERSHEY_SIMPLEX, .38, (180,0,0), 1, cv2.LINE_AA)
        cv2.putText(frame,f"TARGETS: {n}",(8,34),
                    cv2.FONT_HERSHEY_SIMPLEX, .30, (0,200,50), 1, cv2.LINE_AA)
        cv2.putText(frame,time.strftime("%H:%M:%S"),(8,48),
                    cv2.FONT_HERSHEY_SIMPLEX, .28, (100,0,0), 1, cv2.LINE_AA)

        # Glitch effekti (tasodifan)
        if self.glitch_active:
            gy = random.randint(0, h-20)
            gh = random.randint(2, 8)
            gx = random.randint(-20, 20)
            strip = frame[gy:gy+gh, :].copy()
            frame[gy:gy+gh, :] = 0
            nx1 = max(0, gx); nx2 = min(w, w+gx)
            sx1 = max(0, -gx); sx2 = sx1 + (nx2-nx1)
            if sx2 <= strip.shape[1]:
                frame[gy:gy+gh, nx1:nx2] = strip[:, sx1:sx2]

        # Top-right status
        st_txt = f"SCANNING" if n==0 else f"{n} ACQUIRED"
        st_col = (0,150,30) if n>0 else (0,0,150)
        (sw,_),_ = cv2.getTextSize(st_txt, cv2.FONT_HERSHEY_SIMPLEX, .34, 1)
        cv2.putText(frame, st_txt,(w-sw-8,18),
                    cv2.FONT_HERSHEY_SIMPLEX, .34, st_col, 1, cv2.LINE_AA)

    def _tk_draw(self, cw, ch):
        c = self.vid
        sz = 40  # burchak chiziq uzunligi

        # Taktik to'rtburchak burchaklar (qizil)
        for col, width in [(REDDIM, 1), (RED, 1)]:
            o = 1 if col==RED else 0
            c.create_line(o+2,o+sz, o+2,o+2, o+sz,o+2, fill=col, width=width)
            c.create_line(cw-sz-o,o+2, cw-o-2,o+2, cw-o-2,o+sz, fill=col, width=width)
            c.create_line(o+2,ch-sz-o, o+2,ch-o-2, o+sz,ch-o-2, fill=col, width=width)
            c.create_line(cw-sz-o,ch-o-2, cw-o-2,ch-o-2, cw-o-2,ch-sz-o, fill=col, width=width)

        # Markaziy tactical crosshair
        cx=cw//2; cy=ch//2
        gap = 40; arm = 22
        c.create_line(cx-gap-arm, cy, cx-gap, cy, fill=REDDIM, width=1)
        c.create_line(cx+gap, cy, cx+gap+arm, cy, fill=REDDIM, width=1)
        c.create_line(cx, cy-gap-arm, cx, cy-gap, fill=REDDIM, width=1)
        c.create_line(cx, cy+gap, cx, cy+gap+arm, fill=REDDIM, width=1)
        c.create_oval(cx-4,cy-4,cx+4,cy+4, outline=REDDIM, width=1)

        # Scan line indikatoru
        sy = int(self.scan_y * ch)
        c.create_line(2, sy, 16, sy, fill=GREEN, width=1)
        c.create_line(cw-16, sy, cw-2, sy, fill=GREEN, width=1)
        c.create_text(20, sy, text="►", fill=GREENDIM, font=("Courier",6), anchor="w")
        c.create_text(cw-20, sy, text="◄", fill=GREENDIM, font=("Courier",6), anchor="e")

        # Glitch chiziq
        if self.glitch_active:
            gy = random.randint(0, ch)
            c.create_line(0, gy, cw, gy, fill=REDDIM, width=1, dash=(2,8))

    # ══════════════════════════════════════════════════════════
    #  PANEL CHIZUVLARI
    # ══════════════════════════════════════════════════════════
    def _draw_matrix(self):
        c = self.matrix_cv; c.delete("all")
        w = c.winfo_width() or 200; h = 120
        cw = max(1, w // 20)
        for col in self.matrix_cols:
            for row in range(12):
                char_y = (col["y"] + row) % 20
                char = col["chars"][int(char_y) % 20]
                brightness = max(0, 1 - row * 0.1)
                if row == 0:
                    color = WHITE2
                elif brightness > 0.5:
                    color = GREEN
                else:
                    color = GREENDIM
                px = col["x"] * cw + cw//2
                py = row * 10 + 6
                if py < h and px < w:
                    try:
                        c.create_text(px, py, text=char, fill=color,
                                      font=("Courier", 7), anchor="center")
                    except: pass

    def _draw_radar(self):
        c = self.radar_cv; c.delete("all")
        w = c.winfo_width() or 270; h = 130
        cx, cy, rr = w//2, h//2, 52

        # Halqalar
        for r2,col in [(rr,REDDIM),(int(rr*.66),REDDARK),(int(rr*.33),REDDARK)]:
            c.create_oval(cx-r2,cy-r2,cx+r2,cy+r2, outline=col, width=1)

        # Kesishma chiziqlari
        for ang in [0,45,90,135]:
            rad = math.radians(ang)
            c.create_line(cx+rr*math.cos(rad), cy+rr*math.sin(rad),
                          cx-rr*math.cos(rad), cy-rr*math.sin(rad), fill=REDDARK, width=1)

        # Sweep glow (qizil)
        a = self.spin_a
        for i in range(0, 40, 1):
            ang = math.radians(a - i)
            fade = max(0, 1 - i/39)
            sw_col = lerp_c(REDDARK, REDGLOW, fade)
            r_s = int(rr*(1 - i/80))
            if r_s > 4:
                x2 = cx+r_s*math.cos(ang); y2 = cy+r_s*math.sin(ang)
                c.create_line(cx, cy, x2, y2, fill=sw_col, width=1)

        # Radar qo'li
        ang_r = math.radians(a)
        c.create_line(cx, cy, cx+rr*math.cos(ang_r), cy+rr*math.sin(ang_r), fill=RED, width=2)

        # Markaz
        c.create_oval(cx-3,cy-3,cx+3,cy+3, fill=RED, outline="")

        # Topilgan targetlar
        tracks = [(tid,tr) for tid,tr in self.tracker.tracks.items() if tr["age"]>0]
        for i,(tid,tr) in enumerate(tracks):
            ang3 = math.radians(i*(360/max(len(tracks),1)) + self.spin_a*0.3)
            dist = 0.4 + .18*(i%2)
            bx = cx + rr*dist*math.cos(ang3)
            by = cy + rr*dist*math.sin(ang3)
            col = GREEN if tr["status"]=="GRANTED" else RED
            c.create_oval(bx-4,by-4,bx+4,by+4, fill=col, outline="")
            c.create_text(bx, by-12, text=tr["name"][:6],
                          fill=col, font=("Courier",5))

    def _draw_sys(self):
        c = self.sys_cv; c.delete("all")
        w = c.winfo_width() or 260
        t2 = time.time()
        bars = [
            ("CPU", int(18+12*abs(math.sin(t2*.7))), RED),
            ("MEM", 52, AMBER2),
            ("GPU", int(45+10*abs(math.sin(t2*.4))), CYAN2),
            ("FPS", min(100, int(self.fps/30*100)), GREEN),
        ]
        for i,(lbl,val,col) in enumerate(bars):
            y = 4+i*19
            c.create_text(4, y+6, text=lbl, fill=MUTED2, font=("Courier",7), anchor="w")
            bx, bw = 38, w-88
            c.create_rectangle(bx,y, bx+bw,y+12, fill=CARD, outline=REDDIM)
            fw = max(2, int(bw*min(val,100)/100))
            c.create_rectangle(bx+1,y+1, bx+fw,y+11, fill=col, outline="")
            c.create_text(bx+bw+4, y+6, text=f"{val}%", fill=col, font=("Courier",7), anchor="w")

    def _draw_signal(self):
        c = self.sig_cv; c.delete("all")
        w = c.winfo_width() or 200
        bw = (w - 10) // len(self.signal_bars)
        for i, val in enumerate(self.signal_bars):
            x = 5 + i * bw
            bh = int(val * 22)
            col = GREEN if val > 0.6 else AMBER2 if val > 0.3 else RED
            c.create_rectangle(x, 26-bh, x+bw-2, 26, fill=col, outline="")

    def _draw_live_dot(self):
        c = self.dot_cv; c.delete("all")
        tv = (math.sin(self.tick)+1)/2
        r = int(3+2*tv)
        col = RED if self.glitch_active else GREEN
        c.create_oval(8-r,8-r,8+r,8+r, fill=col, outline="")

    def _draw_bar(self):
        tracks = [tr for tr in self.tracker.tracks.values() if tr["age"]>0]
        n = len(tracks)
        self.cnt_lbl.configure(text=f"{n:02d}")
        if not tracks:
            self.conf_lbl.configure(text="CONFIDENCE: --.--%", text_color=MUTED2)
            self.threat_lbl.configure(text="THREAT: NONE", text_color=MUTED2)
            return
        avg = sum(t["match"] for t in tracks)/len(tracks)
        unknown = sum(1 for t in tracks if t["name"]=="UNKNOWN")
        col = GREEN if avg>65 else AMBER2 if avg>40 else RED
        self.conf_lbl.configure(text=f"CONFIDENCE: {avg:.1f}%", text_color=col)
        if unknown == 0:
            self.threat_lbl.configure(text="THREAT: LOW", text_color=GREEN)
        elif unknown < 2:
            self.threat_lbl.configure(text="THREAT: MED", text_color=AMBER2)
        else:
            self.threat_lbl.configure(text="THREAT: HIGH", text_color=RED)

    # ══════════════════════════════════════════════════════════
    #  DETECTION KARTOCHKALARI
    # ══════════════════════════════════════════════════════════
    def _update_cards(self):
        live = {tid:tr for tid,tr in self.tracker.tracks.items() if tr["age"]>0}

        for tid in list(self.det_cards):
            if tid not in live:
                try: self.det_cards[tid].destroy()
                except: pass
                del self.det_cards[tid]

        for tid, tr in live.items():
            nm=tr["name"]; match=tr["match"]; st=tr["status"]
            granted = st=="GRANTED"
            st_col = GREEN if granted else RED
            bdr_col = GREEN if granted else RED
            st_txt = f"■ CLEARED" if granted else "■ FLAGGED"

            if tid not in self.det_cards:
                card = ctk.CTkFrame(self.card_frame, fg_color=CARD,
                                    border_color=bdr_col, border_width=1, corner_radius=0)
                card.pack(fill="x", pady=2)
                self.det_cards[tid] = card

                hf = ctk.CTkFrame(card, fg_color="transparent")
                hf.pack(fill="x", padx=6, pady=(6,2))

                # Hex ID box
                hex_id = f"#{tid:03X}"
                ctk.CTkLabel(hf, text=hex_id, width=40, height=36, fg_color=REDDARK,
                             corner_radius=0, font=("Courier", 9, "bold"),
                             text_color=st_col).pack(side="left", padx=(0,6))

                info = ctk.CTkFrame(hf, fg_color="transparent")
                info.pack(side="left", fill="x", expand=True)
                ctk.CTkLabel(info, text=nm[:18], font=("Courier", 8, "bold"),
                             text_color=WHITE2, anchor="w").pack(anchor="w")
                ctk.CTkLabel(info, text=st_txt, font=("Courier", 7),
                             text_color=st_col, anchor="w").pack(anchor="w")

                pb = ctk.CTkProgressBar(card, height=4, corner_radius=0,
                                        progress_color=(GREEN if match>60 else RED),
                                        fg_color=REDDARK)
                pb.set(match/100); pb.pack(fill="x", padx=6, pady=1)

                sf = ctk.CTkFrame(card, fg_color="transparent")
                sf.pack(fill="x", padx=6, pady=(0,6))
                for lbl2, val in [("MATCH",f"{match:.1f}%"),
                                   ("ID",f"TGT-{tid:03d}"),
                                   ("STS",st[:7])]:
                    bf2 = ctk.CTkFrame(sf, fg_color=REDDARK, corner_radius=0,
                                       border_color=REDDIM, border_width=1)
                    bf2.pack(side="left", padx=(0,3))
                    ctk.CTkLabel(bf2, text=lbl2, font=("Courier",5), text_color=MUTED2).pack(padx=5,pady=(2,0))
                    ctk.CTkLabel(bf2, text=val, font=("Courier",7,"bold"), text_color=st_col).pack(padx=5,pady=(0,2))
            else:
                # Mavjud kartani yangilash
                card = self.det_cards[tid]
                try:
                    ch2 = card.winfo_children()
                    if ch2:
                        hf = ch2[0]; hfc = hf.winfo_children()
                        if len(hfc) >= 2:
                            hfc[0].configure(text=f"#{tid:03X}", text_color=st_col)
                            ic = hfc[1].winfo_children()
                            if len(ic) >= 2:
                                ic[0].configure(text=nm[:18])
                                ic[1].configure(text=st_txt, text_color=st_col)
                    if len(ch2) >= 2:
                        ch2[1].set(match/100)
                        ch2[1].configure(progress_color=(GREEN if match>60 else RED))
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
                self.status_lbl.configure(text="◈ NO FACE DETECTED", text_color=MUTED2)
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
                icon = "√" if st=="GRANTED" else "×"
                self._log(f"[{ts}] {icon} {nm}  {match:.1f}%  {st}")

            try: self.rq.put_nowait(dets)
            except queue.Full: pass

            nf = len([d for d in dets if d[1]!="UNKNOWN"])
            msg = f"■ {nf} TARGET(S) IDENTIFIED" if nf else "◈ UNKNOWN DETECTED"
            col = GREEN if nf else AMBER2
            self.status_lbl.configure(text=msg, text_color=col)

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

    def _log(self, msg):
        self.log_buf.insert(0, msg)
        self.log_buf = self.log_buf[:100]

    def _clock(self):
        self.clk_lbl.configure(text=time.strftime("%H:%M:%S"))
        self.after(1000, self._clock)

    def on_close(self):
        self.cap.release(); self.destroy()

# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = PhantomApp()
    app.protocol("WM_DELETE_WINDOW", app.on_close)
    app.mainloop()
