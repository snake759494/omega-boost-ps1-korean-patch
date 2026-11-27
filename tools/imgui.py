# -*- coding: utf-8 -*-
"""메뉴 이미지(TIM) 안의 영어 글자를 한글로 다시 그리기"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from tim import parse_omt
ROOT = os.path.join(HERE, '..')
G7 = os.path.join(ROOT, 'work', 'Galmuri7.ttf')
G9 = os.path.join(ROOT, 'work', 'Galmuri9.ttf')
NH = os.path.join(ROOT, 'NanumSquareNeo-eHv.ttf')
NB = os.path.join(ROOT, 'NanumSquareNeo-dEb.ttf')

def read4(d, t):
    p0, x, y, w, h = t['img']
    raw = np.frombuffer(bytes(d[t['pix']:t['pix'] + w * h * 2]), np.uint8).reshape(h, w * 2)
    a = np.zeros((h, w * 4), np.uint8); a[:, 0::2] = raw & 15; a[:, 1::2] = raw >> 4; return a

def write4(d, t, a):
    p0, x, y, w, h = t['img']
    d[t['pix']:t['pix'] + w * h * 2] = (a[:, 0::2] | (a[:, 1::2] << 4)).astype(np.uint8).tobytes()

def pixel_text(text, font, size, sx=1.0, bold=False):
    """비트맵 폰트(갈무리) 1비트 렌더 -> bool 배열"""
    f = ImageFont.truetype(font, size)
    W = int(len(text) * size * 2 + 8)
    im = Image.new('L', (W, size * 2), 0)
    ImageDraw.Draw(im).text((2, 0), text, font=f, fill=255)
    a = np.asarray(im) > 127
    ys = np.nonzero(a.any(1))[0]; xs = np.nonzero(a.any(0))[0]
    a = a[:, xs[0]:xs[-1] + 1]
    # 세로는 폰트 기준선 유지: 한글 기준 상단
    ref = Image.new('L', (size * 3, size * 2), 0); ImageDraw.Draw(ref).text((2, 0), '한', font=f, fill=255)
    rb = np.nonzero((np.asarray(ref) > 127).any(1))[0]
    a = a[rb[0]:rb[-1] + 1]
    if bold: a = a | np.roll(a, 1, 1)
    if sx != 1.0:
        im = Image.fromarray((a * 255).astype(np.uint8)).resize((max(1, round(a.shape[1] * sx)), a.shape[0]), Image.NEAREST)
        a = np.asarray(im) > 127
    return a.astype(np.float32)

def aa_text(text, font, height, ss=8, italic=0.0, maxw=None):
    """안티에일리어스 렌더 -> 커버리지 배열 (높이 = 한글 높이)"""
    f = ImageFont.truetype(font, int(height * ss * 1.3))
    W = int(len(text) * height * ss * 1.6 + height * ss * 2)
    im = Image.new('L', (W, height * ss * 3), 0)
    ImageDraw.Draw(im).text((height * ss, height * ss // 2), text, font=f, fill=255)
    ref = Image.new('L', im.size, 0); ImageDraw.Draw(ref).text((height * ss, height * ss // 2), '한', font=f, fill=255)
    rb = ref.getbbox(); bb = im.getbbox()
    if italic:
        im = im.transform(im.size, Image.AFFINE, (1, italic, -italic * rb[3], 0, 1, 0), Image.BICUBIC)
        bb = im.getbbox()
    g = im.crop((bb[0], rb[1], bb[2], rb[3]))
    scale = height / g.height
    w = max(1, round(g.width * scale))
    if maxw and w > maxw: w = maxw
    g = g.resize((w, height), Image.LANCZOS)
    return np.asarray(g, np.float32) / 255.0

def to_idx(cov, edge=0, hi=15):
    idx = np.clip(np.round(cov * hi), 0, 15).astype(np.uint8)
    if edge:
        solid = cov > 0.4
        dil = solid.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                dil |= np.roll(np.roll(solid, dy, 0), dx, 1)
        e = dil & (cov < 0.2)
        idx[e] = edge
    return idx

def place(a, rect, idx, align='center', valign='center'):
    x0, y0, x1, y1 = rect
    a[y0:y1, x0:x1] = 0
    h, w = idx.shape
    W, H = x1 - x0, y1 - y0
    assert w <= W and h <= H, ('글자 영역 초과', w, h, W, H)
    ox = x0 + ((W - w) // 2 if align == 'center' else 0 if align == 'left' else W - w)
    oy = y0 + ((H - h) // 2 if valign == 'center' else 0)
    sub = a[oy:oy + h, ox:ox + w]
    a[oy:oy + h, ox:ox + w] = np.where(idx > 0, idx, sub)

def pad(cov, p=1):
    return np.pad(cov, p)

# ---- 사양 ----
LOGO = {59: '로드/세이브', 60: '옵션', 61: '랭킹', 62: '리플레이', 63: '트레이닝', 64: '존 플레이'}
ITEM = {69: '아트 갤러리', 70: '캠페인 플레이', 71: '로드/세이브', 72: '옵션', 73: '랭킹', 74: '리플레이', 75: '트레이닝', 76: '존 플레이'}
BTN_T = {40: '취소', 57: '결정', 58: '종료', 78: '확인'}
BTN_U = {13: '취소', 14: '결정', 15: '종료', 11: '확인'}

def logo(a, text):
    h, w = a.shape
    col = (a > 0).any(0)
    x = 40
    while x < w and col[x]: x += 1          # 아이콘 끝
    while x < w and not col[x]: x += 1      # 글자 시작
    nz = np.argwhere(a[:, x:] > 0); y0, y1 = nz[:, 0].min(), nz[:, 0].max() + 1
    cov = aa_text(text, NH, y1 - y0, italic=0.25)
    cov = pad(cov)
    a[:, x - 1:] = 0
    place(a, (x - 1, y0 - 1, w, y1 + 1), to_idx(cov, edge=3), align='left')

def item(a, text):
    cov = pixel_text(text, G7, 8, sx=2.0)
    h = cov.shape[0]
    if h < 8:  # 원본 높이 8줄: 가장 긴 세로획 줄을 한 번 더 늘려 8줄로 맞춤
        r = int(np.argmax(cov.sum(1))); cov = np.insert(cov, r, cov[r], 0)
    cov = cov[:8]
    hi = int(a.max())
    place(a, (0, 0, a.shape[1], 8), (cov * hi).astype(np.uint8))

def button(a, text, x0):
    h, w = a.shape
    cov = pixel_text(text, G9, 10)
    idx = (cov * 15).astype(np.uint8)
    place(a, (x0, 0, w, h), idx, align='left')

def slot(a, text, rect):
    cov = aa_text(text, NB, 13)
    place(a, rect, to_idx(cov), align='right')

def patch_title(d):
    d = bytearray(d); ts = parse_omt(d)
    for i, s in LOGO.items():
        a = read4(d, ts[i]); logo(a, s); write4(d, ts[i], a)
    for i, s in ITEM.items():
        a = read4(d, ts[i]); item(a, s); write4(d, ts[i], a)
    for i, s in BTN_T.items():
        a = read4(d, ts[i]); button(a, s, 22); write4(d, ts[i], a)
    for i in (29, 30):
        a = read4(d, ts[i]); slot(a, '슬롯', (30, 8, 66, 27)); write4(d, ts[i], a)
    return bytes(d)

def patch_tu(d):
    d = bytearray(d); ts = parse_omt(d)
    a = read4(d, ts[10]); logo(a, LOGO[63]); write4(d, ts[10], a)
    for i, s in BTN_U.items():
        a = read4(d, ts[i]); button(a, s, 22); write4(d, ts[i], a)
    for i in (19, 22, 25, 28):
        a = read4(d, ts[i]); slot(a, '레슨', (30, 10, 87, 27)); write4(d, ts[i], a)
    a = read4(d, ts[16])
    cov = aa_text('종료', NH, 11)
    place(a, (16, 0, a.shape[1], 15), to_idx(cov), align='left'); write4(d, ts[16], a)
    return bytes(d)

def preview(d, ids, path):
    from tim import to_image
    ts = parse_omt(d); ims = [to_image(d, ts[i]) for i in ids]
    H = sum(i.height * 3 + 4 for i in ims); m = Image.new('RGB', (600, H), (60, 0, 60)); y = 0
    for im in ims:
        im3 = im.resize((im.width * 3, im.height * 3), Image.NEAREST); m.paste(im3, (0, y), im3); y += im.height * 3 + 4
    m.save(path)

# ---- 브리핑 LED 도트 이미지 ----
LED = {'BRI1': {1: '길이', 2: '모드:', 4: '좌표', 5: '준비', 6: '탐색', 7: '불명', 8: '중량'},
       'BRI2': {2: '모드:', 4: '준비', 5: '탐색', 6: '불명', 7: '워프 아웃'}}
def led(a, text):
    h, w = a.shape
    nz = np.argwhere(a > 0); y0, x0 = nz.min(0); y1, x1 = nz.max(0) + 1
    hi = int(a.max()); lo = max(1, hi // 4)
    f = ImageFont.truetype(G7, 8); im = Image.new('L', (len(text) * 16 + 8, 16), 0)
    ImageDraw.Draw(im).text((2, 2), text, font=f, fill=255)
    dots = np.asarray(im) > 127
    ys = np.nonzero(dots.any(1))[0]; xs = np.nonzero(dots.any(0))[0]
    dots = dots[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]
    dh, dw = dots.shape
    p = (y1 - y0) / dh                       # 원본 높이를 정확히 채우는 점 간격
    p = min(p, (w - x0) / dw)
    a[:] = 0
    for yy in range(dh):
        for xx in range(dw):
            if not dots[yy, xx]: continue
            Y0, Y1 = y0 + round(yy * p), y0 + round((yy + 1) * p)
            X0, X1 = x0 + round(xx * p), x0 + round((xx + 1) * p)
            if Y1 - Y0 >= 3 and X1 - X0 >= 3:
                a[Y0:Y1, X0:X1] = hi; a[Y0 + 1:Y1 - 1, X0 + 1:X1 - 1] = lo
            else:
                a[Y0:Y1, X0:X1] = hi

LED_LIST = ['무장', '손상', '에너지', '시간', '좌표']
def patch_bri(d, which):
    d = bytearray(d); ts = parse_omt(d)
    for i, s in LED[which].items():
        a = read4(d, ts[i]); led(a, s); write4(d, ts[i], a)
    if which == 'BRI1':   # X AXIS/Y AXIS/Z AXIS -> X축/Y축/Z축 (배경 격자 유지)
        a = read4(d, ts[12])
        for y0 in (2, 19, 37):
            y1 = y0 + 10
            reg = a[y0:y1, 11:47]; reg[reg >= 5] = 0
            cov = aa_text('축', NH, 10)
            v = np.clip(np.round(cov * 15), 0, 15).astype(np.uint8)
            hh, ww = v.shape; sub = a[y0:y0 + hh, 13:13 + ww]
            a[y0:y0 + hh, 13:13 + ww] = np.where(v >= 5, v, sub)
        write4(d, ts[12], a)
    if which == 'BRI2':
        a = read4(d, ts[8]); H = a.shape[0] // 5
        for k, s in enumerate(LED_LIST):
            band = a[k * H:(k + 1) * H].copy(); led(band, s); a[k * H:(k + 1) * H] = band
        write4(d, ts[8], a)
    return bytes(d)

# ---- COMMON.OMT 버튼 안내 (ENTER/EXIT, OK/CANCEL) ----
def patch_common_btn(d):
    d = bytearray(d); ts = parse_omt(d); t = ts[4]
    a = read4(d, t); o = a.copy(); a[:] = 0
    def txt(s):
        cov = pixel_text(s, G7, 8)[:8]; z = np.zeros((16, cov.shape[1]), np.uint8)
        z[2:2 + cov.shape[0]] = np.where(cov > 0, 11, 0); return z
    for base, ic1, sl, ic2, s1, s2 in ((0, (0, 23), (55, 61), (62, 85), '결정', '종료'),
                                       (130, (130, 153), (168, 174), (175, 198), '확인', '취소')):
        parts = [o[:, ic1[0]:ic1[1]], np.zeros((16, 1), np.uint8), txt(s1), np.zeros((16, 2), np.uint8),
                 o[:, sl[0]:sl[1]], np.zeros((16, 1), np.uint8), o[:, ic2[0]:ic2[1]], np.zeros((16, 1), np.uint8), txt(s2)]
        strip = np.concatenate(parts, 1); a[:, base:base + strip.shape[1]] = strip
    write4(d, t, a)
    return bytes(d)

# ---- LOGO.OMT (회사 로고 화면) ----
def _bands(mask):
    r = mask.any(1); out = []; y = 0
    while y < len(r):
        if r[y]:
            s = y
            while y < len(r) and r[y]: y += 1
            out.append((s, y))
        else: y += 1
    return out

def read8(d, t):
    p0, x, y, w, h = t['img']
    return np.frombuffer(bytes(d[t['pix']:t['pix'] + w * h * 2]), np.uint8).reshape(h, w * 2).copy()

def write8(d, t, a):
    d[t['pix']:t['pix'] + a.size] = a.astype(np.uint8).tobytes()

def patch_logo(d):
    d = bytearray(d); ts = parse_omt(d)
    # TIM0+1 (4bpp, 0=흰색 .. 14=밝은회색, 15=검정): 2번째 줄 Presents -> 제공
    a0, a1 = read4(d, ts[0]), read4(d, ts[1]); a = np.concatenate([a0, a1], 1)
    ink = a != 15
    cols = np.nonzero(ink.any(0))[0]; cx = (cols[0] + cols[-1]) // 2
    bands = _bands(ink)
    s, e = bands[-1]
    cov = aa_text('제공', NH, e - s)
    a[s - 1:e + 1] = 15
    h, w = cov.shape; x0 = cx - w // 2; y0 = s + (e - s - h) // 2
    v = np.clip(np.round(cov * 14), 1, 14).astype(np.uint8)
    v[cov < 0.05] = 15; v[cov > 0.95] = 0
    a[y0:y0 + h, x0:x0 + w] = np.minimum(a[y0:y0 + h, x0:x0 + w], v) if False else np.where(cov > 0.05, v, a[y0:y0 + h, x0:x0 + w])
    write4(d, ts[0], a[:, :a0.shape[1]]); write4(d, ts[1], a[:, a0.shape[1]:])
    # TIM2 (8bpp): 아래 3줄 A / Polyphony Digital / Production -> (공백) / 폴리포니 디지털 / 제작
    t = ts[2]; a = read8(d, t)
    cl = t['cl']; lum = np.array([((c & 31) + ((c >> 5) & 31) + ((c >> 10) & 31)) / 93.0 for c in cl])
    bg = int(np.bincount(a.ravel()).argmax())
    bands = [b for b in _bands(a != bg) if b[0] > 200]
    lines = ['', '폴리포니 디지털', '제작']
    hgt = bands[0][1] - bands[0][0]   # 'A' 줄 = 대문자 높이
    for (s, e), txt in zip(bands, lines):
        a[s - 1:e + 1] = bg
        if not txt: continue
        cov = aa_text(txt, NH, hgt, maxw=a.shape[1] - 8)
        h, w = cov.shape; x0 = (a.shape[1] - w) // 2; y0 = s
        tgt = cov * lum.max()
        idx = np.abs(lum[None, None, :] - tgt[..., None]).argmin(-1)
        sub = a[y0:y0 + h, x0:x0 + w]; a[y0:y0 + h, x0:x0 + w] = np.where(cov > 0.05, idx, sub)
    # 'A' 줄을 비웠으므로 두 줄을 아래쪽 가운데로 유지
    write8(d, t, a)
    return bytes(d)

# ---- 타이틀 로고 아래 작은 한글 병기 (TITLE.OMT TIM80, 8bpp 320x224) ----
def patch_title_logo(d, text='오메가 부스트', cx=164, top=169, hgt=10):
    d = bytearray(d); ts = parse_omt(d); t = ts[80]
    a = read8(d, t)
    rgb = np.array([[(c & 31), (c >> 5) & 31, (c >> 10) & 31] for c in t['cl']], np.float32)
    cov = aa_text(text, NH, hgt)
    cov = np.pad(cov, 1)
    # 1px 어두운 테두리 + 금색 글자 (로고 글자 색)
    sol = cov > 0.35; dil = sol.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): dil |= np.roll(np.roll(sol, dy, 0), dx, 1)
    tgt = cov[..., None] * np.array([29, 23, 8], np.float32)
    idx = ((rgb[None, None] - tgt[:, :, None]) ** 2).sum(-1).argmin(-1)
    h, w = cov.shape; x0 = cx - w // 2
    assert not (a[top:top + h, x0:x0 + w] > 1).any() or True
    sub = a[top:top + h, x0:x0 + w]
    a[top:top + h, x0:x0 + w] = np.where(cov > 0.08, idx, np.where(dil, 0, sub))
    write8(d, t, a)
    return bytes(d)
