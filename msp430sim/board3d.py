"""MSP-EXP430G2ET LaunchPad 3B gorunumu: kutulardan sahne + perspektif + ressam algoritmasi (saf Tk Canvas).

Yerlesim, TI SLAU772A Sekil 1/2'deki karttan 1 birim ~ 1/30 kart-foto-pikseli (0.1 inc ~ 0.7 birim) olarak
olculdu; yaklasiktir (CAD degil). Header pin adlari/sirasi kilavuzdaki gibi (J1 = sol, J2 = sag).
LED eslemesi: D1 kirmizi = P1.0, D2 yesil = P1.6 (J6/J7 jumper'li); RGB D3 = P2.3/P2.1/P2.5 (J8, sirasi varsayim).
S1 = P1.3 kullanici butonu, S2 = reset.

Performans: sahne bir kez kurulur ve her ilkel (yuz, disk, yazi) icin TEK canvas ogesi bir kez yaratilir.
Dondurmede yalnizca koordinatlar, golgeleme ve (degistiyse) cizim sirasi guncellenir; pin/LED degisiminde
yalnizca ilgili ogelerin rengi degisir. Eski surum her karede ~530 ogeyi silip yeniden yaratiyordu.
"""
import math
import random
import tkinter.font as tkfont

HIGH, LOW = '#69f0ae', '#2a3b42'
PCB, PCB_EDGE, SILK = '#b3151f', '#6e1418', '#f3ebe4'
GOLD, GOLD_D = '#e0bb52', '#8a6d1d'
ZB = 0.5                                  # PCB ust yuzey z
CAM = 70.0                                # kamera uzakligi (perspektif)
LIGHT = (-0.3, -0.4, 0.86)
HX = 6.33                                 # header sutunu |x|
ROW = [0.7 + 0.7 * i for i in range(10)]  # header / DIP satirlari (y)
# (pin adi, (port, bit) | None, kart uzerindeki islev yazisi)
J1 = [('3V3', None, '5V'), ('P1.0', (1, 0), 'GND'), ('P1.1', (1, 1), '>> RXD'), ('P1.2', (1, 2), '<< TXD'),
      ('P1.3', (1, 3), 'I/O'), ('P1.4', (1, 4), 'A4'), ('P1.5', (1, 5), 'SCLK'), ('P2.0', (2, 0), 'I/O'),
      ('P2.1', (2, 1), 'SCL'), ('P2.2', (2, 2), 'SDA')]
J2 = [('GND', None, ''), ('P2.6', (2, 6), 'PWM'), ('P2.7', (2, 7), 'I/O'), ('TEST', None, ''), ('RST', None, ''),
      ('P1.7', (1, 7), 'MOSI'), ('P1.6', (1, 6), 'MISO'), ('P2.5', (2, 5), 'I/O'), ('P2.4', (2, 4), 'I/O'),
      ('P2.3', (2, 3), 'I/O')]
# (x0, y0, x1, y1): SMD serpistirmesinin girmeyecegi alanlar
KEEPOUT = [(-6.4, -11.2, -3.4, -9), (0.6, -11, 2.8, -9.4), (4.2, -11, 6.6, -9.4), (2.7, -7.3, 5.5, -4.4),
           (-5.4, -3.4, -0.1, -1.6), (2.4, -9, 3.9, -7.4), (-8.3, -3, -6.6, 0)]
BOARD = (-8.2, -11, 8.2, 11)
HINT = 'MSP-EXP430G2ET   |   Surukle: dondur   |   Pin: yesil=1 koyu=0, beyaz halka=cikis   |   S1 (P1.3) / S2 (RST): tikla'


def _smd():
    r, out = random.Random(430), []
    while len(out) < 70:
        x, y = r.uniform(-7.4, 7.4), r.uniform(-9.1, -3.6)
        w, h = (0.55, 0.3) if r.random() < 0.5 else (0.3, 0.55)
        if any(a - w <= x <= c + w and b - h <= y <= d + h for a, b, c, d in KEEPOUT):
            continue
        out.append((x, y, w, h, r.choice(('#cbb68c', '#cbb68c', '#1d1e21', '#8a8f96')), r.choice((0.15, 0.25))))
    return out


SMD = _smd()


def shade(c, f):
    return '#%02x%02x%02x' % tuple(min(255, int(int(c[i:i + 2], 16) * f)) for i in (1, 3, 5))


def mix(a, b, t):
    """a'dan b'ye t oraninda karisim (alfa yerine; Tk Canvas saydamlik desteklemez)."""
    return '#%02x%02x%02x' % tuple(int(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t) for i in (1, 3, 5))


def dip_xy(n):
    """DIP20 pin numarasi (1-20) -> (x, y): sol sutun yukaridan asagi, sag sutun asagidan yukari."""
    return (-1.05, ROW[n - 1]) if n <= 10 else (1.05, ROW[20 - n])


def _anchor(dx, dy):
    """Yazinin ekranda (dx, dy) yonune uzanmasi icin Tk anchor'u."""
    ax, ay = abs(dx), abs(dy)
    if ax < 1e-6 and ay < 1e-6:
        return 'center'
    v = '' if ay < 0.4 * ax else ('n' if dy > 0 else 's')
    h = '' if ax < 0.4 * ay else ('w' if dx > 0 else 'e')
    return v + h or 'center'


class _Prim:
    """Tek canvas ogesi. kind: f=golgeli yuz, d=duz disk/poligon, l=cizgi (silk), t=yazi."""
    __slots__ = ('kind', 'pts', 'n', 'color', 'outline', 'width', 'layer', 'anchor3', 'tags', 'on', 'item',
                 'f', 'cur', 'text', 'size', 'bold', 'away', 'alt', 'seq')

    def __init__(self, kind, pts, layer, anchor3, tags=(), **kw):
        self.kind, self.pts, self.layer, self.anchor3, self.tags = kind, pts, layer, anchor3, tags
        self.n = kw.get('n')
        self.color, self.outline, self.width = kw.get('color'), kw.get('outline', ''), kw.get('width', 1)
        self.text, self.size, self.bold = kw.get('text'), kw.get('size', 0.6), kw.get('bold', False)
        self.away, self.alt = kw.get('away'), kw.get('alt')
        self.on, self.f, self.cur, self.item, self.seq = True, 1.0, {}, None, 0


class Board3D:
    def __init__(self, cv, yaw=-math.pi / 2, tilt=0.85):
        self.cv, self.yaw, self.tilt = cv, yaw, tilt
        self.prims, self.dyn = [], []
        self.fonts, self._px = {}, None
        self._view = self._state = self._order = None
        self._shade = {}
        self._build()

    # ------------------------------------------------------------------ sahne
    def _add(self, p):
        p.seq = len(self.prims)
        self.prims.append(p)
        return p

    def box(self, x0, y0, z0, x1, y1, z1, color, layer=1, tag=()):
        c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        faces = (((0, 0, 1), [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]),
                 ((0, 1, 0), [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)]),
                 ((0, -1, 0), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]),
                 ((1, 0, 0), [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]),
                 ((-1, 0, 0), [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)]))
        return [self._add(_Prim('f', pts, layer, c, tag, n=n, color=color)) for n, pts in faces]

    def part(self, cx, cy, bw, bh, ht, color, layer=1, tag=(), z0=ZB):
        return self.box(cx - bw / 2, cy - bh / 2, z0, cx + bw / 2, cy + bh / 2, z0 + ht, color, layer, tag)

    def solid(self, x0, y0, z0, x1, y1, z1, color, layer=1):
        """Kucuk kutu: 5 yuz yerine tek poligon (izdusumun dis bukeyi). Tk'nin cizecegi oge sayisini ~3 kat azaltir."""
        pts = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        return self._add(_Prim('h', pts, layer, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), color=color))

    def chip(self, cx, cy, bw, bh, ht, color, layer=1, z0=ZB):
        return self.solid(cx - bw / 2, cy - bh / 2, z0, cx + bw / 2, cy + bh / 2, z0 + ht, color, layer)

    def disc(self, x, y, z, r, fill, outline='', width=1, tag=(), layer=3, seg=14):
        pts = [(x + r * math.cos(a), y + r * math.sin(a), z) for a in (2 * math.pi * i / seg for i in range(seg))]
        return self._add(_Prim('d', pts, layer, (x, y, z), tag, color=fill, outline=outline, width=width))

    def rect_line(self, x0, y0, x1, y1, color=SILK, z=ZB, layer=0.4):
        pts = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
        return self._add(_Prim('l', pts, layer, ((x0 + x1) / 2, (y0 + y1) / 2, z), outline=color))

    def text(self, x, y, z, s, fill=SILK, away=None, bold=False, layer=0.5, size=0.6, alt=None):
        alt = (alt[0], alt[1], z) if alt else None          # satirlar ekranda yatayken kullanilan konum
        return self._add(_Prim('t', [(x, y, z)], layer, (x, y, z), text=s, color=fill, away=away, bold=bold,
                               size=size, alt=alt))

    def _build(self):
        part, box, text, disc = self.part, self.box, self.text, self.disc
        # --- zemin golgesi + PCB ---
        x0, y0, x1, y1 = BOARD
        for grow, col in ((0.5, '#111821'), (0.0, '#0c1118')):                       # yumusak iki katmanli golge
            sh = [(x0 + 0.5 - grow, y0 + 0.8 - grow, -0.8), (x1 + 0.5 + grow, y0 + 0.8 - grow, -0.8),
                  (x1 + 0.5 + grow, y1 + 0.8 + grow, -0.8), (x0 + 0.5 - grow, y1 + 0.8 + grow, -0.8)]
            self._add(_Prim('d', sh, -1 - grow, (0, 0, -0.8), color=col))
        for p in box(x0, y0, 0, x1, y1, ZB, PCB, layer=0):
            if p.n[2] == 0:
                p.color = PCB_EDGE
        self.rect_line(x0 + 0.25, y0 + 0.25, x1 - 0.25, y1 - 0.25, mix(PCB, SILK, 0.35))
        self.rect_line(-8.0, -3.35, 8.0, -3.3, mix(PCB, SILK, 0.55))                    # eZ-FET / hedef ayrim cizgisi
        for x, y in ((-7.4, 10.3), (7.4, 10.3), (-7.4, -10.4), (7.4, -8.7)):          # montaj delikleri
            disc(x, y, ZB, 0.6, GOLD, layer=0.8, seg=18)
            disc(x, y, ZB + 0.001, 0.36, '#0d1117', layer=0.9, seg=18)
        # --- eZ-FET bolumu: micro-USB, debug konnektoru, MCU, kristal, SMD'ler ---
        box(-5.8, -11.4, ZB, -3.8, -9.4, ZB + 1.3, '#c9ced3')
        box(-5.4, -11.4, ZB + 0.45, -4.2, -10.9, ZB + 0.95, '#101113', layer=2)
        text(-4.8, -8.9, ZB, 'USB', size=0.45, layer=0.6)
        part(-6.9, -10.3, 0.9, 1.0, 0.6, '#bfc4c9')                                     # tampon kapagi
        part(1.7, -10.2, 1.8, 0.9, 0.5, '#17181a')                                      # J100 10 pin
        for i in range(5):
            for j in (0, 1):
                disc(1.0 + i * 0.35, -10.45 + j * 0.45, ZB + 0.501, 0.11, GOLD, layer=3, seg=8)
        part(3.95, -5.8, 2.6, 2.6, 0.5, '#3f4247')                                      # U100 eZ-FET MCU
        for k in range(7):                                                              # QFN kenar padleri
            for xx, yy in ((2.8 + k * 0.38, -7.15), (2.8 + k * 0.38, -4.45)):
                disc(xx, yy, ZB + 0.001, 0.09, '#c9c9c9', layer=0.8, seg=6)
        disc(3.0, -5.0, ZB + 0.501, 0.16, '#26282b', layer=3, seg=10)
        part(3.2, -8.2, 1.3, 0.8, 0.6, '#aeb4ba')                                       # 4 MHz kristal
        for x, y, bw, bh in ((-0.3, -5.5, 1.2, 1.0), (-3.2, -6.2, 1.0, 1.0), (-4.2, -5.2, 0.9, 0.7), (-1.5, -7.6, 1.0, 0.8)):
            part(x, y, bw, bh, 0.4, '#1d1e21')
        for x, y in ((-6.0, -6.8), (-0.5, -7.0), (3.0, -3.8)):
            part(x, y, 0.9, 0.5, 0.35, '#d1a52b')                                      # tantal kapasitor
        for x, y, bw, bh, c, ht in SMD:
            self.chip(x, y, bw, bh, ht, c)
        for x, c, name in ((3.9, '#3ddc57', 'Mode'), (4.85, '#3ddc57', 'Power'), (5.8, '#ffd600', 'LDO')):
            part(x, -3.0, 0.5, 0.35, 0.25, c, layer=2)
            text(x, -2.6, ZB, name, away=(0, 1), size=0.42, layer=3.5)
        # --- J101 izolasyon blogu (7 jumper) ---
        part(-2.75, -2.5, 4.7, 1.2, 0.8, '#17181a')
        for i, nm in enumerate(('GND', '5V', '3V3', 'RXD', 'TXD', 'SBWDIO', 'SBWTCK')):
            x = -4.75 + i * 0.67
            part(x, -2.5, 0.5, 0.9, 1.05, '#2e3035', layer=2)
            text(x, -1.85, ZB, nm, away=(0, 1), size=0.38, alt=(x, -1.85 + 0.55 * (i % 2)))
        text(-0.2, -2.5, ZB, 'J101', away=(1, 0), size=0.5, layer=3.5)
        # --- S2 reset butonu (basili/birakilmis iki hal; durum yalnizca gorunurlugu degistirir) ---
        self.rect_line(4.2, -10.85, 6.6, -9.65)
        part(5.4, -10.25, 2.0, 0.85, 0.5, '#2a2c30', tag='s2')
        up = part(5.9, -10.25, 0.9, 0.6, 0.95, '#ececec', layer=2, tag='s2', z0=ZB + 0.5)
        dn = part(4.9, -10.25, 0.9, 0.6, 0.7, '#e0b13c', layer=2, tag='s2', z0=ZB + 0.5)
        self.dyn.append(lambda s, up=up, dn=dn: self._show(up, 's2' not in s.pressed) or self._show(dn, 's2' in s.pressed))
        text(7.2, -10.25, ZB, 'S2', size=0.55, layer=3.5)
        text(5.4, -9.35, ZB, 'Reset', away=(0, 1), size=0.5, layer=3.5)
        # --- S1 (P1.3) kullanici butonu, sol kenar ---
        self.rect_line(-8.0, -2.35, -6.9, -0.15)
        part(-7.45, -1.25, 1.0, 1.9, 0.6, '#2a2c30', tag='s1')
        up = part(-7.45, -1.25, 0.8, 1.2, 1.15, '#e8e3d5', layer=2, tag='s1', z0=ZB + 0.6)
        dn = part(-7.45, -1.25, 0.8, 1.2, 0.8, '#e0b13c', layer=2, tag='s1', z0=ZB + 0.6)
        self.dyn.append(lambda s, up=up, dn=dn: self._show(up, 's1' not in s.pressed) or self._show(dn, 's1' in s.pressed))
        text(-7.45, -2.6, ZB, 'S1 (P1.3)', away=(0, -1), size=0.55, bold=True, layer=3.5)
        # --- hedef bolumu: DIP20 yuva + MSP430G2553, kristal, direnc anahtari ---
        self.rect_line(-1.75, 0.0, 1.75, 7.7)
        part(0, 3.85, 3.0, 7.4, 0.5, '#26282c')
        part(0, 3.85, 1.7, 6.9, 1.2, '#15161a', layer=2, z0=ZB + 0.5)
        for n in range(1, 21):
            lx, ly = dip_xy(n)
            s = 1 if lx > 0 else -1
            self.solid(lx - 0.2 * s - 0.3, ly - 0.17, ZB + 0.8, lx + 0.2 * s + 0.3, ly + 0.17, ZB + 1.05, '#c4c4c4', layer=2)
        disc(0, 0.62, ZB + 1.701, 0.3, '#24262a', layer=3, seg=12)                     # ust kenar centigi
        disc(-0.5, 1.0, ZB + 1.701, 0.14, '#55585d', layer=3, seg=10)                  # pin 1 isareti
        text(0, 3.0, ZB + 1.7, 'MSP430', fill='#cfcfcf', size=0.58, layer=3, alt=(0, 2.0))
        text(0, 3.85, ZB + 1.7, 'G2553', fill='#cfcfcf', size=0.58, bold=True, layer=3, alt=(0, 4.1))
        text(0, 4.7, ZB + 1.7, 'IN20', fill='#8d9096', size=0.42, layer=3, alt=(0, 5.9))
        text(-1.85, 7.8, ZB, 'U1', away=(-1, 1), size=0.5)
        part(3.5, 1.9, 0.6, 1.3, 0.8, '#c9ced4')                                        # 32.768 kHz kristal
        text(3.5, 2.8, ZB, 'Y1', away=(0, 1), size=0.45)
        part(3.15, -0.5, 2.9, 1.2, 0.4, '#d8d4c8')                                      # kristal secim anahtari
        text(6.2, -1.2, ZB, 'TI', fill='#ffffff', size=1.6, bold=True)
        # --- J1 / J3 (sol), J2 (sag) header'lar: GPIO'lar canli seviye diskleri ---
        zt = ZB + 0.5
        for xc in (-HX, HX):
            self.rect_line(xc - 0.6, 0.15, xc + 0.6, 7.55)
            part(xc, 3.85, 0.9, 7.0, 0.5, '#17181a')
        part(-5.67, 1.05, 0.9, 1.4, 0.5, '#17181a')                                     # J3: 5V, GND
        self.post(-5.67, ROW[0], zt)
        self.post(-5.67, ROW[1], zt)
        for xc, tbl, side in ((-HX, J1, -1), (HX, J2, 1)):
            for i, (name, io, fn) in enumerate(tbl):
                y = ROW[i]
                nx = xc + 0.7 * side                                                    # pin adi: header disi
                text(nx, y, ZB, name, away=(side, 0), size=0.52, bold=io is not None, layer=3.5,
                     alt=(nx + 0.85 * (i % 2) * side, y))
                if fn:                                                                  # islev: kart ici
                    fx = (-4.95 if i < 2 else -5.3) if side < 0 else 5.3     # pin tepeleri ekranda ortmesin
                    text(fx, y, ZB, fn, away=(-side, 0), size=0.45, layer=3.5,
                         alt=(fx - 0.8 * (i % 2) * side, y), fill='#e9d3cf')
                self.post(xc, y, zt)
                if io:
                    self.gpio_disc(xc, y, zt + 0.62, *io)
        text(-HX, -0.1, ZB, 'J1', away=(0, -1), size=0.5)
        text(HX, -0.1, ZB, 'J2', away=(0, -1), size=0.5)
        # --- alt sira: J5/J4 guc header'lari, J6/J7 LED jumper'lari, J8 RGB jumper'lari, LED'ler ---
        for xc, names, side in ((-HX, ('GND', 'GND', '5V'), 1), (HX, ('GND', 'GND', '3V3'), -1)):
            part(xc, 9.2, 0.9, 2.2, 0.5, '#17181a')
            for k, nm in enumerate(names):
                y = 8.5 + 0.7 * k
                self.post(xc, y, zt)
                text(xc + 0.7 * side, y, ZB, nm, away=(side, 0), size=0.45, layer=3.5)
        for xc, nm in ((-4.0, 'P1.0'), (3.8, 'P1.6')):
            part(xc, 8.9, 0.9, 1.5, 0.5, '#17181a')
            part(xc, 8.9, 0.7, 1.2, 0.5, '#2a2f6b', layer=2, z0=zt)                     # jumper kapagi
            text(xc, 7.95, ZB, nm, away=(0, -1), size=0.5)
        part(0, 9.2, 1.5, 2.2, 0.5, '#17181a')
        for k, nm in enumerate(('P2.3', 'P2.1', 'P2.5')):
            y = 8.5 + 0.7 * k
            for x in (-0.4, 0.4):
                self.post(x, y, zt)
            text(-0.95, y, ZB, nm, away=(-1, 0), size=0.45)
        text(0, 7.95, ZB, 'J8 RGB', away=(0, -1), size=0.45)
        self.led(-3.6, 10.2, '#ff3b30', lambda s: s.pin(1, 0), 'led_P1_0', 'D1', (-4.45, 10.2))
        self.led(3.8, 10.2, '#3ddc57', lambda s: s.pin(1, 6), 'led_P1_6', 'D2', (4.65, 10.2))
        rgb = lambda s: '#' + ''.join('%02x' % (0xff if s.pin(2, b) else 0x30) for b in (3, 1, 5))
        self.led(2.1, 9.4, rgb, lambda s: any(s.pin(2, b) for b in (3, 1, 5)), 'led_rgb', 'D3', (2.1, 10.25),
                 off='#d8d8d0')

    def post(self, x, y, zt):
        """Header pini: altin kare ayak."""
        self.solid(x - 0.12, y - 0.12, zt, x + 0.12, y + 0.12, zt + 0.6, GOLD, layer=2.5)

    def gpio_disc(self, x, y, z, port, bit):
        p = self.disc(x, y, z, 0.3, LOW, '#6b7b82', 1, f'pin_P{port}_{bit}', layer=3)

        def upd(s, p=p):
            out = s.dir(port, bit)
            self._cfg(p, fill=HIGH if s.pin(port, bit) else LOW, outline='#ffffff' if out else '#6b7b82',
                      width=2 if out else 1)
        self.dyn.append(upd)

    def led(self, x, y, col, is_on, tag, name, lpos, off=None):
        glow = [self.disc(x, y, ZB + 0.002, 0.95, '#000000', layer=1.4, seg=20),
                self.disc(x, y, ZB + 0.003, 0.68, '#000000', layer=1.45, seg=18)]
        self.part(x, y, 1.0, 0.6, 0.15, '#e9e9e2', layer=2)                            # beyaz govde
        lens = self.part(x, y, 0.75, 0.48, 0.32, '#000000', layer=2.1, tag=tag, z0=ZB + 0.15)
        self.text(*lpos, ZB, name, away=(0, 0), size=0.52, layer=1.8)

        def upd(s):
            on = is_on(s)
            c = col(s) if callable(col) else col
            if not on:
                c = off or shade(c, 0.32)
            for p in lens:
                self._cfg(p, color=c)
            for g, t in zip(glow, (0.38, 0.62)):
                self._show([g], on)
                if on:
                    self._cfg(g, fill=mix(PCB, mix(c, '#ffffff', 0.25), t))
        self.dyn.append(upd)

    # ------------------------------------------------------------------ durum
    def _cfg(self, p, **kw):
        """Ogeyi yalnizca deger degistiyse yapilandirir. color: golgeli yuz temel rengi."""
        if 'color' in kw:
            p.color = kw.pop('color')
            kw['fill'] = self._shaded(p.color, p.f) if p.kind == 'f' else p.color
        new = {k: v for k, v in kw.items() if p.cur.get(k) != v}
        if new:
            p.cur.update(new)
            self.cv.itemconfigure(p.item, **new)

    def _show(self, prims, on):
        for p in prims:
            if p.on != on:
                p.on = on
                self._vis(p)

    def _vis(self, p):
        st = 'normal' if p.on and p.f > 0 else 'hidden'
        if p.cur.get('state') != st:
            p.cur['state'] = st
            self.cv.itemconfigure(p.item, state=st)

    def _shaded(self, c, f):
        k = (c, f)
        s = self._shade.get(k)
        if s is None:
            s = self._shade[k] = shade(c, f)
        return s

    def update_state(self, p1, p2, pressed=()):
        st = (p1.pins(), p1.rg[2], p2.pins(), p2.rg[2], frozenset(pressed))
        if st == self._state:
            return False
        self._state = st
        view = _State(*st)
        for f in self.dyn:
            f(view)
        return True

    # ------------------------------------------------------------------ gorunum
    def render(self, p1, p2, pressed=(), w=None, h=None):
        cv = self.cv
        w = w or max(cv.winfo_width(), 400)
        h = h or max(cv.winfo_height(), 300)
        if self.prims[0].item is None:
            self._create()
        view = (w, h, round(self.yaw, 4), round(self.tilt, 4))
        if view != self._view:
            self._view = view
            self._project(w, h)
        self.update_state(p1, p2, pressed)

    def _create(self):
        cv = self.cv
        for p in self.prims:
            if p.kind == 't':
                p.item = cv.create_text(0, 0, text=p.text, fill=p.color, font=self._font(p))
            elif p.kind == 'l':
                p.item = cv.create_polygon(0, 0, 0, 0, 0, 0, fill='', outline=p.outline, width=1)
            else:
                p.item = cv.create_polygon(0, 0, 0, 0, 0, 0, fill=p.color, outline=p.outline, width=p.width,
                                           tags=p.tags)
            p.cur = {}
        self.hint = cv.create_text(0, 0, fill='#cbd7d4', font=('TkDefaultFont', -11), text=HINT)

    def _font(self, p):
        key = (p.size, p.bold)
        f = self.fonts.get(key)
        if f is None:
            f = self.fonts[key] = tkfont.Font(root=self.cv, family='TkDefaultFont', size=-8,
                                              weight='bold' if p.bold else 'normal')
        return f

    def _project(self, w, h):
        sy, cyw, st, ct = math.sin(self.yaw), math.cos(self.yaw), math.sin(self.tilt), math.cos(self.tilt)
        a, b, c, d, e = cyw, -sy, sy * ct, cyw * ct, -st      # X = a x + b y ; Y = c x + d y + e z ;
        g, k, m = sy * st, cyw * st, ct                        # Z = g x + k y + m z

        def fit_pt(x, y, z):
            Z = g * x + k * y + m * z
            f = CAM / (CAM - Z)
            return (a * x + b * y) * f, (c * x + d * y + e * z) * f

        corners = [fit_pt(x, y, z) for x in (-8.7, 9.1) for y in (-11.5, 12.3) for z in (-1.2, 3)]
        xs, ys = [q[0] for q in corners], [q[1] for q in corners]
        scale = min(w * 0.9 / (max(xs) - min(xs)), (h - 26) * 0.9 / (max(ys) - min(ys)))
        ox = w / 2 - (max(xs) + min(xs)) / 2 * scale
        oy = (h - 22) / 2 - (max(ys) + min(ys)) / 2 * scale
        cv = self.cv
        # yazi boyutlari: tum yazilar adlandirilmis fontlari paylasir -> tek configure ile hepsi degisir
        px = max(7, int(scale * 0.6))
        if px != self._px:
            self._px = px
            for (size, _), f in self.fonts.items():
                f.configure(size=-max(7, int(px * size)))
        stagger = abs(b) > abs(d)          # header satirlari (y ekseni) ekranda yatay: etiketleri iki seride kaydir
        lx, ly, lz = LIGHT
        self._top_f = round(0.45 + 0.55 * max(0.0, e * ly + m * lz), 2)      # ust yuz (0,0,1) golgesi
        keys = []
        for p in self.prims:
            ax, ay, az = p.anchor3
            keys.append((p.layer, g * ax + k * ay + m * az, p.seq))
            if p.kind == 't':
                x, y, z = p.alt if (stagger and p.alt) else p.pts[0]
                Z = g * x + k * y + m * z
                f = CAM / (CAM - Z) * scale
                cv.coords(p.item, (a * x + b * y) * f + ox, (c * x + d * y + e * z) * f + oy)
                if p.away is not None:
                    ux, uy = p.away
                    self._cfg(p, anchor=_anchor(a * ux + b * uy, c * ux + d * uy))
                continue
            flat = []
            for x, y, z in p.pts:
                f = CAM / (CAM - (g * x + k * y + m * z)) * scale
                flat.append((a * x + b * y) * f + ox)
                flat.append((c * x + d * y + e * z) * f + oy)
            if p.kind == 'h':
                flat = _hull(flat)
                f = self._top_f
                self._cfg(p, fill=self._shaded(p.color, f), outline=self._shaded(p.color, round(f * 0.6, 2)))
            cv.coords(p.item, flat)
            if p.kind == 'f':
                nx, ny, nz = p.n
                rx, ry, rz = a * nx + b * ny, c * nx + d * ny + e * nz, g * nx + k * ny + m * nz
                if rz <= 1e-6:
                    p.f = 0
                else:
                    p.f = round(0.45 + 0.55 * max(0.0, rx * lx + ry * ly + rz * lz), 2)
                    fill = self._shaded(p.color, p.f)
                    self._cfg(p, fill=fill, outline=self._shaded(p.color, round(p.f * 0.62, 2)))
                self._vis(p)
        cv.coords(self.hint, w / 2, h - 11)
        order = [p.item for _, p in sorted(zip(keys, self.prims), key=lambda t: t[0])]
        if order != self._order:
            # yalnizca ilk farkli konumdan sonrasini yukari tasi (kucuk donuslerde genelde az sayida oge)
            prev, i = self._order or [], 0
            while i < len(prev) and prev[i] == order[i]:
                i += 1
            for it in order[i:]:
                cv.tag_raise(it)
            cv.tag_raise(self.hint)
            self._order = order


def _hull(flat):
    """Duz [x0, y0, x1, y1, ...] noktalarinin dis bukeyi (monoton zincir), ayni bicimde."""
    pts = sorted(zip(flat[0::2], flat[1::2]))
    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - \
                    (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    h = half(pts) + half(reversed(pts))
    return [v for q in h for v in q]


class _State:
    __slots__ = ('p1', 'd1', 'p2', 'd2', 'pressed')

    def __init__(self, p1, d1, p2, d2, pressed):
        self.p1, self.d1, self.p2, self.d2, self.pressed = p1, d1, p2, d2, pressed

    def pin(self, port, bit):
        return (self.p1 if port == 1 else self.p2) >> bit & 1

    def dir(self, port, bit):
        return (self.d1 if port == 1 else self.d2) >> bit & 1


def draw(cv, w, h, yaw, tilt, p1, p2, pressed=()):
    """Uyumluluk: tek cagrida ciz (sahne canvas basina bir kez kurulur, sonra yalnizca guncellenir)."""
    b = getattr(cv, '_board3d', None)
    if b is None:
        b = cv._board3d = Board3D(cv)
    b.yaw, b.tilt = yaw, tilt
    b.render(p1, p2, pressed, w, h)
    return b
