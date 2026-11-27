# -*- coding: utf-8 -*-
"""영어 UI 한글화: 폰트 글리프 추가(COMMON.OMT), 2바이트 한글 코드 후킹, 문자열 교체"""
import os, sys, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from omtlib import split_omt, join_omt, resize
from mips import assemble
import strings_ko as SK
import modes_ko as MK

ROOT = os.path.join(HERE, '..')
G7 = os.path.join(ROOT, 'work', 'Galmuri7.ttf')
NB = os.path.join(ROOT, 'NanumSquareNeo-cBd.ttf')
NH = os.path.join(ROOT, 'NanumSquareNeo-eHv.ttf')
PREV = os.path.join(ROOT, 'work', 'preview')

CAVE = 0x8011f600
CAVE_END = 0x80120000
LEAD = 0x80
BAD_LOW = {0x00, 0x0a, 0x20, 0x25}

def exe_off(a): return a - 0x80010000 + 0x800

# ---------------- 음절 코드 배정 ----------------
def collect():
    sets = {c: set() for c in '0125'}
    for f, o, a, k in SK.S:
        syl = {c for c in k if '가' <= c <= '힣'}
        for m in MK.modes(f, o): sets[m] |= syl
    sets['5'] |= set(SK.ETA_BRI1[4])
    return sets

def assign_codes(allsyl):
    codes = {}; low = 1
    for ch in sorted(allsyl):
        while low in BAD_LOW: low += 1
        assert low < 256
        codes[ch] = low; low += 1
    return codes

def encode(text, codes):
    out = bytearray()
    for ch in text:
        if '가' <= ch <= '힣': out += bytes([LEAD, codes[ch]])
        else:
            b = ch.encode('ascii'); out += b
    return bytes(out)

# ---------------- 글리프 렌더 ----------------
def ink(img):
    a = np.asarray(img, np.float32) / 255.0
    return a

def render_ss(ch, font, px_h, box_w, ss=8):
    """한글 1자를 슈퍼샘플링으로 (box_w x px_h) 커버리지 배열로"""
    f = ImageFont.truetype(font, px_h * ss * 1.25)
    im = Image.new('L', (px_h * ss * 3, px_h * ss * 3), 0)
    ImageDraw.Draw(im).text((px_h * ss // 2, px_h * ss // 2), ch, font=f, fill=255)
    ref = Image.new('L', im.size, 0); ImageDraw.Draw(ref).text((px_h * ss // 2, px_h * ss // 2), '한', font=f, fill=255)
    rb = ref.getbbox(); bb = im.getbbox()
    top, bot = rb[1], rb[3]
    g = im.crop((bb[0], top, bb[2], bot))
    w = min(box_w, max(1, round(g.width / ss * (px_h / ((bot - top) / ss)))))
    g = g.resize((w, px_h), Image.LANCZOS)
    out = np.zeros((px_h, box_w), np.float32)
    x0 = (box_w - w) // 2
    out[:, x0:x0 + w] = np.asarray(g, np.float32) / 255.0
    return out

def g7_cell(ch):
    """소형(모드0): 갈무리7 비트맵, 가로 1.5배, 16x8, 오른쪽/아래 그림자"""
    f = ImageFont.truetype(G7, 8)
    g0 = Image.new('L', (12, 8), 0); ImageDraw.Draw(g0).text((0, 0), ch, font=f, fill=255)
    bb = g0.getbbox(); g0 = g0.crop((bb[0], 0, bb[2], 8))
    w = int(round(g0.width * 1.5))
    g = g0.resize((w, 8), Image.NEAREST)
    a = (np.asarray(g) > 127)
    cell = np.zeros((8, 16), np.uint8)
    x0 = max(0, (15 - w) // 2)
    m = np.zeros((8, 16), bool); m[:, x0:x0 + w] = a[:, :16 - x0]
    sh = np.zeros_like(m); sh[1:, 1:] = m[:-1, :-1]; sh[:, 1:] |= m[:, :-1]; sh[1:, :] |= m[:-1, :]
    cell[sh & ~m] = 3
    cell[m] = 15
    return cell

def outlined(cov, fill_hi=15, edge=3):
    """커버리지 -> 4bpp 인덱스 (외곽선 포함)"""
    h, w = cov.shape
    idx = np.zeros((h, w), np.uint8)
    solid = cov > 0.5
    dil = solid.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            dil |= np.roll(np.roll(solid, dy, 0), dx, 1)
    idx[dil & ~solid] = edge
    v = np.clip(np.round(cov * fill_hi), 0, 15).astype(np.uint8)
    idx = np.where(cov > 0.15, np.maximum(v, edge), idx)
    return idx

# ---------------- COMMON.OMT 재구성 ----------------
M0_CELLS = []   # (rel_v_in_page256, u) for 16x8 cells
def build_common(data, sets, codes):
    tims, tail = split_omt(data)
    t0, t1, t2 = tims[0], tims[1], tims[2]
    resize(t0, 144); resize(t1, 133)
    new = {'flag': 8, 'clut': t1['clut'], 'x': 960, 'y': 465, 'w': 64, 'h': 40, 'pix': bytearray(128 * 40)}
    tims.append(new)
    def arr(tm):
        raw = np.frombuffer(bytes(tm['pix']), np.uint8).reshape(tm['h'], tm['w'] * 2)
        a = np.zeros((tm['h'], tm['w'] * 4), np.uint8); a[:, 0::2] = raw & 15; a[:, 1::2] = raw >> 4; return a
    def put(tm, a):
        tm['pix'] = bytearray((a[:, 0::2] | (a[:, 1::2] << 4)).astype(np.uint8).tobytes())
    A0, A1, A2, A5 = arr(t0), arr(t1), arr(t2), arr(new)
    tabs = {m: {} for m in '012'}
    # 모드2: TIM0 72..144, 14x24 칸
    for i, ch in enumerate(sorted(sets['2'])):
        r, c = divmod(i, 18); assert r < 3, '모드2 공간 부족'
        u, v = c * 14, 72 + r * 24
        cov = render_ss(ch, NH, 19, 13)
        g = outlined(cov)
        A0[v + 1:v + 20, u:u + 13] = g[:, :13]
        tabs['2'][ch] = (u, v, 14, 24)
    # 모드1: TIM1 48..118, 10x14 칸 (page256 rel v = 48+)
    for i, ch in enumerate(sorted(sets['1'])):
        r, c = divmod(i, 25); assert r < 5, '모드1 공간 부족'
        u, v = c * 10, 48 + r * 12
        cov = render_ss(ch, NB, 11, 10)
        g = outlined(cov, edge=2)
        A1[v + 1:v + 12, u:u + 10] = g
        tabs['1'][ch] = (u, v, 10, 12)
    # 모드0: TIM2 24..48 (page rel 168..192), 새 TIM 0..40 (rel 209..249), 16x8 칸
    slots = [(2, 24 + r * 8) for r in range(3)] + [(5, r * 8) for r in range(5)] + [(1, 109), (1, 117), (1, 125)]
    i = 0
    for ch in sorted(sets['0']):
        r, c = divmod(i, 16); assert r < len(slots), '모드0 공간 부족 %d' % len(sets['0'])
        which, y = slots[r]; u = c * 16
        cell = g7_cell(ch)
        if which == 2: A2[y:y + 8, u:u + 16] = cell; relv = 144 + y
        elif which == 1: A1[y:y + 8, u:u + 16] = cell; relv = y
        else: A5[y:y + 8, u:u + 16] = cell; relv = 209 + y
        tabs['0'][ch] = (u, relv, 8, 8)
        i += 1
    put(t0, A0); put(t1, A1); put(t2, A2); put(new, A5)
    out = join_omt(tims, tail)
    assert len(out) <= 25 * 2048, len(out)
    # 미리보기
    pv = [A0[72:144], A1[48:120], A2[24:48], A5[:40]]
    W = 256; H = sum(p.shape[0] + 2 for p in pv); m = np.zeros((H, W), np.uint8); y = 0
    for p in pv: m[y:y + p.shape[0]] = p * 17; y += p.shape[0] + 2
    Image.fromarray(m).resize((W * 3, H * 3), Image.NEAREST).save(os.path.join(PREV, 'glyphs.png'))
    return out, tabs

# ---------------- 후킹 코드 ----------------
# 모드5 (브리핑 빨간 글씨, 페이지 832 = BRI OMT TIM9) 글리프 배치
M5_SHARED = {'도': (80, 16), '착': (92, 16)}               # V/W 자리 (두 파일 모두 안 씀)
M5_BRI2 = '불명오류검사결과'; M5_BRI2_U = (32, 44, 56, 68, 104, 116, 128, 140)   # BRI2: S~Y 자리
def m5_layout(syl):
    lay = dict(M5_SHARED)
    for ch, u in zip(M5_BRI2, M5_BRI2_U): lay[ch] = (u, 16)
    rest = sorted(c for c in syl if c not in lay)
    for k, ch in enumerate(rest): lay[ch] = (k * 12, 64)          # BRI1: TIM9 아래 확장 줄
    assert set(lay) >= set(syl) and len(rest) <= 21
    return lay
def m5_glyph(ch):
    return outlined(render_ss(ch, NH, 13, 11))
def m5_paint(a, lay, chars):
    for ch in chars:
        u, v = lay[ch]
        a[v:v + 15, u:u + 12] = 0
        a[v + 1:v + 14, u:u + 11] = m5_glyph(ch)
def build_code(tabs, codes, m5=()):
    T = {}
    for m in '012':
        arr = bytearray(512)
        for ch, (u, v, w, h) in tabs[m].items():
            struct.pack_into('<H', arr, codes[ch] * 2, u | (v << 8))
        T[m] = bytes(arr)
    src = '''
# ---- 공용: 한글 1음절 그리기 (a0=리드, a1=트레일) ----
KCHAR:
 addiu sp,sp,-24
 sw ra,16(sp)
 addiu t0,zero,0x80
 bne a0,t0,KBAD
 move t1,a1
 j KSET
 nop
KBAD:
 move t1,zero
KSET:
 lui t0,%hi(GIDX)
 sw t1,%lo(GIDX)(t0)
 lui t0,0x8009
 lw v0,0x7b44(t0)
 nop
 sw v0,20(sp)
 jalr v0
 addiu a0,zero,0x80
 lw v0,20(sp)
 lui t0,0x8004
 addiu t0,t0,-0x68a8
 bne v0,t0,KDONE
 nop
 jalr v0
 addiu a0,zero,0x81
KDONE:
 lw ra,16(sp)
 nop
 jr ra
 addiu sp,sp,24

# ---- printf 일반 문자 ----
HM:
 sltiu t0,a0,0x80
 bnez t0,HMP
 lw t1,0x38(sp)
 nop
 lbu a1,0(t1)
 nop
 beqz a1,HMEND
 addiu t1,t1,1
 jal KCHAR
 sw t1,0x38(sp)
HMEND:
 j 0x8003a91c
 nop
HMP:
 lw v0,0xa4(s3)
 nop
 jalr v0
 nop
 j 0x8003a91c
 nop

# ---- printf %s ----
HS:
 sltiu t0,a0,0x80
 bnez t0,HSP
 nop
 lbu a1,0(s0)
 nop
 beqz a1,HSEND
 nop
 jal KCHAR
 addiu s0,s0,1
HSEND:
 j 0x8003a8e0
 nop
HSP:
 lw v0,0xa4(s3)
 nop
 jalr v0
 nop
 j 0x8003a8e0
 nop

# ---- 조회: 모드0 (bf4) ----
LK0:
 andi t0,a1,0xff
 sltiu t1,t0,0x80
 beqz t1,LK0K
 nop
 j 0x80054bfc
 addiu v0,a1,-0x41
LK0K:
 sltiu t1,t0,0x82
 beqz t1,LKNO
 lui t2,%hi(GIDX)
 lw t2,%lo(GIDX)(t2)
 nop
 sll t2,t2,1
 lui t3,%hi(TAB0)
 addu t3,t3,t2
 lhu t3,%lo(TAB0)(t3)
 nop
 beqz t3,LKNO
 andi t1,t0,1
 sll t1,t1,3
 addu t3,t3,t1
 lui t1,0x0808
 or t3,t3,t1
 sw t3,0(a2)
 jr ra
 addiu v0,zero,1
LKNO:
 jr ra
 move v0,zero

# ---- 조회: 모드1 (eb4) ----
LK1:
 sltiu t1,v0,0x80
 beqz t1,LK1K
 nop
 j 0x80054ebc
 addiu v1,v0,-0x20
LK1K:
 lui t2,%hi(GIDX)
 lw t2,%lo(GIDX)(t2)
 nop
 sll t2,t2,1
 lui t3,%hi(TAB1)
 addu t3,t3,t2
 lhu t3,%lo(TAB1)(t3)
 nop
 beqz t3,LKNO
 lui t1,0x0d0a
 or t3,t3,t1
 sw t3,0(a0)
 jr ra
 addiu v0,zero,1

# ---- 조회: 모드2 (f78) ----
LK2:
 sltiu t1,v1,0x80
 beqz t1,LK2K
 nop
 j 0x80054f80
 addiu v0,zero,0x6e
LK2K:
 lui t2,%hi(GIDX)
 lw t2,%lo(GIDX)(t2)
 nop
 sll t2,t2,1
 lui t3,%hi(TAB2)
 addu t3,t3,t2
 lhu t3,%lo(TAB2)(t3)
 nop
 beqz t3,LKNO
 lui t1,0x180e
 or t3,t3,t1
 sw t3,0(a0)
 jr ra
 addiu v0,zero,1

# ---- 결과화면 문자 객체 (0x80045098) ----
RF1:
 lui t9,0x8005
 j RFC
 addiu t9,t9,0x4eb4
RF2:
 lui t9,0x8005
 addiu t9,t9,0x4f78
RFC:
 lbu a1,0(s2)
 nop
 sltiu t0,a1,0x80
 bnez t0,RFGO
 nop
 lbu t0,1(s2)
 nop
 beqz t0,RFGO
 move a1,zero
 addiu t1,zero,0x80
 lbu t2,0(s2)
 nop
 beq t2,t1,RFOK
 nop
 move t0,zero
RFOK:
 lui t1,%hi(GIDX)
 sw t0,%lo(GIDX)(t1)
 addiu s2,s2,1
 addiu a1,zero,0x80
RFGO:
 jr t9
 nop

LK5:
 sltiu t1,v0,0x80
 beqz t1,LK5K
 nop
 j 0x80054d54
 addiu v1,v0,-0x20
LK5K:
 lui t2,%hi(GIDX)
 lw t2,%lo(GIDX)(t2)
 lui t3,%hi(TAB5)
 addu t3,t3,t2
 lbu t3,%lo(TAB5)(t3)
 nop
 beqz t3,LKNO
 sll t3,t3,1
 lui t1,%hi(SLOT5)
 addu t1,t1,t3
 lhu t3,%lo(SLOT5)(t1)
 lui t1,0x0f0c
 or t3,t3,t1
 sw t3,0(a0)
 jr ra
 addiu v0,zero,1

GIDX:
 .word 0
TAB0:
'''
    code, lab = assemble(src, CAVE, {'TAB1': 0, 'TAB2': 0, 'TAB5': 0, 'SLOT5': 0})
    tab_base = lab['TAB0']
    lab_ext = {'TAB0': tab_base, 'TAB1': tab_base + 512, 'TAB2': tab_base + 1024, 'TAB5': tab_base + 1536, 'SLOT5': tab_base + 1536 + 256 - 2}
    code, lab = assemble(src, CAVE, lab_ext)
    # 라벨 재확인
    assert lab['TAB0'] == tab_base
    t5 = bytearray(256); sl = b''
    for i, ch in enumerate(sorted(m5)):
        t5[codes[ch]] = i + 1; u, v = m5[ch]; sl += struct.pack('<H', u | (v << 8))
    blob = code + T['0'] + T['1'] + T['2'] + bytes(t5) + sl
    assert CAVE + len(blob) <= CAVE_END, hex(CAVE + len(blob))
    hooks = {
        0x8003a90c: assemble('j %d\n nop' % lab['HM'], 0x8003a90c)[0],
        0x8003a8d0: assemble('j %d\n nop' % lab['HS'], 0x8003a8d0)[0],
        0x80054bf4: assemble('j %d\n move a2,a0' % lab['LK0'], 0x80054bf4)[0],
        0x80054eb4: assemble('j %d\n andi v0,a1,0xff' % lab['LK1'], 0x80054eb4)[0],
        0x80054f78: assemble('j %d\n andi v1,a1,0xff' % lab['LK2'], 0x80054f78)[0],
        0x80054d4c: assemble('j %d\n andi v0,a1,0xff' % lab['LK5'], 0x80054d4c)[0],
        0x80045118: assemble('jal %d\n addiu a0,sp,0x18' % lab['RF1'], 0x80045118)[0],
        0x8004512c: assemble('jal %d\n addiu a0,sp,0x18' % lab['RF2'], 0x8004512c)[0],
    }
    return blob, hooks, lab

# ---------------- 문자열 교체 ----------------
def patch_strings(files, codes):
    """files: {'TITLE/TITLE.BIN': bytearray, 'TU/TU.BIN':..., 'SCPS_100.20':...}"""
    report = []
    for f, o, a, k in SK.S:
        d = files[f]
        cur = bytes(d[o:o + len(a)])
        assert cur == a.encode('latin-1'), (f, hex(o), cur, a)
        assert d[o + len(a)] == 0, (f, hex(o))
        # 사용 가능 길이: 원문 + 다음 비영 바이트 전까지의 0 (최대 4바이트 정렬 패딩)
        end = o + len(a) + 1
        lim = (end + 3) & ~3
        while end < lim and d[end] == 0: end += 1
        room = end - o - 1
        enc = encode(k, codes)
        if len(enc) > room:
            report.append('넘침 %s %x %r -> %r (%d>%d)' % (f, o, a, k, len(enc), room)); continue
        d[o:o + room + 1] = enc + b'\0' * (room + 1 - len(enc))
    return report

def title_widths(exe, codes):
    """조종사 칭호 테이블 (ptr,len)의 len을 표시 폭(9px 단위)으로 갱신"""
    base = exe_off(0x800102a4)
    for i in range(15):
        p, l = struct.unpack_from('<II', exe, base + i * 8)
        s = bytes(exe[exe_off(p):exe_off(p) + 40]).split(b'\0')[0]
        w = 0; j = 0
        while j < len(s):
            if s[j] >= 0x80: w += 10; j += 2
            else: w += 9; j += 1
        struct.pack_into('<I', exe, base + i * 8 + 4, max(1, round(w / 9)))

def patch_eta(files, codes):
    f, ins, old, new, text = SK.ETA_BRI1
    d = files[f]
    enc = encode(text, codes)
    assert not any(d[new:new + len(enc) + 1]), '빈 공간 아님'
    d[new:new + len(enc)] = enc
    # lui 다음의 addiu (lo = old) 를 찾아 new 로
    for j in range(ins + 4, ins + 48, 4):
        w = struct.unpack_from('<I', d, j)[0]
        if (w >> 26) == 9 and (w & 0xffff) == old:
            struct.pack_into('<I', d, j, (w & 0xffff0000) | new); return
    raise ValueError('ETA addiu 없음')
