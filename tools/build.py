# -*- coding: utf-8 -*-
"""오메가 부스트 한글패치 빌드: 원본 BIN -> 한글 BIN (파일 크기/위치 동일, 제자리 교체)"""
import os, sys, struct, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from iso import Disc
from tim import parse_omt
from cdecc import fix_sector_mode2form1
import text_ko as T

ROOT = os.path.join(HERE, '..')
SRC = os.path.join(ROOT, 'Omega Boost (Japan) (En,Ja).bin')
DST = os.path.join(ROOT, 'Omega Boost (Korean).bin')
FONT_R = os.path.join(ROOT, 'NanumSquareNeo-bRg.ttf')
FONT_B = os.path.join(ROOT, 'NanumSquareNeo-cBd.ttf')
PREVIEW = os.path.join(ROOT, 'work', 'preview'); os.makedirs(PREVIEW, exist_ok=True)

def render(text, font, size, W, H, align='center', ss=4, yscale=1.0, line_h=None, pad=0):
    """회색 커버리지(0..1) 배열 W x H 반환. 슈퍼샘플링 후 축소."""
    f = ImageFont.truetype(font, size * ss)
    lines = text.split('\n')
    n = len(lines)
    lh = line_h if line_h else H / n
    out = np.zeros((H, W), np.float32)
    for li, ln in enumerate(lines):
        bb = f.getbbox(ln)
        tw = bb[2] - bb[0]
        asc, desc = f.getmetrics()
        img = Image.new('L', (tw + 8 * ss, asc + desc + 4 * ss), 0)
        ImageDraw.Draw(img).text((4 * ss - bb[0], 2 * ss), ln, font=f, fill=255)
        # 실제 잉크 영역만 잘라냄 (세로는 한글 기준 고정 높이 사용)
        ink = img.getbbox()
        hb = f.getbbox('한글')
        top, bot = hb[1] + 2 * ss - ss, hb[3] + 2 * ss + ss
        img = img.crop((ink[0], top, ink[2], bot))
        w = img.width / ss
        h = img.height / ss * yscale
        maxw = W - 2 * pad
        sx = min(1.0, maxw / w)
        tw2 = max(1, int(round(w * sx))); th2 = max(1, int(round(h)))
        small = np.asarray(img.resize((tw2, th2), Image.LANCZOS), np.float32) / 255.0
        if align == 'center': x0 = (W - tw2) // 2
        else: x0 = pad
        y0 = int(round(li * lh + (lh - th2) / 2))
        ys, xs = max(0, y0), max(0, x0)
        ye, xe = min(H, y0 + th2), min(W, x0 + tw2)
        out[ys:ye, xs:xe] = np.maximum(out[ys:ye, xs:xe], small[ys - y0:ye - y0, xs - x0:xe - x0])
        if sx < 1.0: print('  축소 %.2f : %s' % (sx, ln))
    return np.clip(out, 0, 1)

# ---------- OMM (영상 자막, 640x16 8bit) ----------
def build_omm(data, lines, name):
    d = bytearray(data)
    n = struct.unpack_from('<I', d, 0)[0]; assert n == len(lines)
    prev = Image.new('L', (640, 18 * n))
    for i, ln in enumerate(lines):
        # 원본: 가상 640x32 비율 글자를 세로 절반으로 저장 -> 2배 크기로 그린 뒤 세로 0.5
        cov = render(ln, FONT_R, 28, 640, 16, yscale=0.5, pad=8)
        a = (cov ** 0.85 * 192).astype(np.uint8)
        o = 0x18 + i * 0x2814
        d[o:o + 10240] = a.tobytes()
        prev.paste(Image.fromarray(a), (0, i * 18))
    prev.save(os.path.join(PREVIEW, name + '.png'))
    return bytes(d)

# ---------- 4bpp TIM 텍스트 ----------
def write4(d, t, idx):
    p0, x, y, w, h = t['img']
    H, W = idx.shape; assert W == w * 4 and H == h, (W, H, w, h)
    lo = idx[:, 0::2].astype(np.uint8); hi = idx[:, 1::2].astype(np.uint8)
    d[t['pix']:t['pix'] + w * h * 2] = (lo | (hi << 4)).tobytes()

def read4(d, t):
    p0, x, y, w, h = t['img']
    raw = np.frombuffer(bytes(d[t['pix']:t['pix'] + w * h * 2]), np.uint8).reshape(h, w * 2)
    out = np.zeros((h, w * 4), np.uint8); out[:, 0::2] = raw & 15; out[:, 1::2] = raw >> 4
    return out

def build_omt(data, table, name, font, size, center_default=True):
    d = bytearray(data); ts = parse_omt(d)
    prevs = []
    for key, text in table.items():
        ids = key if isinstance(key, tuple) else (key,)
        tl = [ts[i] for i in ids]
        W = sum(t['img'][3] * 4 for t in tl); H = tl[0]['img'][4]
        orig = np.concatenate([read4(d, t) for t in tl], 1)
        bg = 0
        # 원본 정렬 판정: 잉크 좌우 여백
        cols = np.nonzero((orig != bg).any(0))[0]
        lm, rm = cols[0], W - 1 - cols[-1]
        align = 'left' if (name == 'TITLE' and ids[0] >= 42) else 'center'
        nl = text.count('\n') + 1
        cov = render(text, font, size, W, H, align=align, pad=0 if align == 'left' else 2,
                     line_h=H / nl)
        idx = np.clip(np.round(cov * 15), 0, 15).astype(np.uint8)
        x = 0
        for t in tl:
            w = t['img'][3] * 4
            write4(d, t, idx[:, x:x + w]); x += w
        # 미리보기
        cl = tl[0]['cl']
        rgb = np.array([[(c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3] for c in cl], np.uint8)
        im = Image.fromarray(rgb[idx]).resize((W * 2, H * 2), Image.NEAREST)
        prevs.append(im)
    Ht = sum(p.height + 4 for p in prevs); Wt = max(p.width for p in prevs)
    m = Image.new('RGB', (Wt, Ht), (60, 0, 60)); y = 0
    for p in prevs: m.paste(p, (0, y)); y += p.height + 4
    m.save(os.path.join(PREVIEW, name + '.png'))
    return bytes(d)

def main():
    src = Disc(SRC)
    ents = {n: (l, s) for n, l, s, _, _ in src.walk()}
    def get(n): l, s = ents[n]; return src.readfile(l, s)
    new = {}
    # 오프닝: 영상 속 'Alpha core dumped' (영상 44~118프레임) 자막 추가.
    # 자막 칸 수가 고정이라 이어지는 5·6번 줄(좌표 낭독)을 한 줄로 합쳐 칸을 만든다.
    OPEN = ['알파 코어 덤프 완료'] + T.OPEN[:5] + [T.OPEN[5] + T.OPEN[6]] + T.OPEN[7:]
    new['/MOVIE/OPEN.OMM'] = build_omm(get('/MOVIE/OPEN.OMM'), OPEN, 'OPEN')
    mb = bytearray(get('/MOVIE/MOVIE.BIN')); TB = 0x2bcc
    pr = [struct.unpack_from('<2I', mb, TB + 8 * i) for i in range(31)]
    assert pr[0] == (424, 482) and pr[30] == (2883, 2910)
    pr = [(44, 118)] + pr[:5] + [(pr[5][0], pr[6][1])] + pr[7:]
    for i, (a_, b_) in enumerate(pr): struct.pack_into('<2I', mb, TB + 8 * i, a_, b_)
    # 엔딩: 영상 속 HUD 'MODE:READY'(1140~1249)와 'THE ENIAC' 명판(1341~1405) 자막 추가.
    # 6·7번, 9·10번 줄을 각각 한 줄로 합쳐 칸을 만든다.
    E = T.END
    END = E[:2] + ['모드: 준비'] + E[2:4] + ['에니악  펜실베이니아 대학 무어 전기공학부  1944'] + E[4:6] +           [E[6] + '  ' + E[7], E[8], E[9] + ' ' + E[10]]
    EB = TB + 31 * 8
    pe = [struct.unpack_from('<2I', mb, EB + 8 * i) for i in range(11)]
    assert pe[0] == (1090, 1112) and pe[10] == (1896, 1947)
    pe = pe[:2] + [(1140, 1249)] + pe[2:4] + [(1341, 1405)] + pe[4:6] + [(pe[6][0], pe[7][1]), pe[8], (pe[9][0], pe[10][1])]
    for i, (a_, b_) in enumerate(pe): struct.pack_into('<2I', mb, EB + 8 * i, a_, b_)
    new['/MOVIE/MOVIE.BIN'] = bytes(mb)
    new['/MOVIE/END.OMM'] = build_omm(get('/MOVIE/END.OMM'), END, 'END')
    new['/TITLE/TITLE.OMT'] = build_omt(get('/TITLE/TITLE.OMT'), T.TITLE, 'TITLE', FONT_R, 13)
    new['/TU/TU.OMT'] = build_omt(get('/TU/TU.OMT'), T.TU, 'TU', FONT_B, 12)
    import imgui
    new['/TITLE/TITLE.OMT'] = imgui.patch_title_logo(imgui.patch_title(new['/TITLE/TITLE.OMT']))
    new['/TU/TU.OMT'] = imgui.patch_tu(new['/TU/TU.OMT'])
    new['/LOGO/LOGO.OMT'] = imgui.patch_logo(get('/LOGO/LOGO.OMT'))
    new['/BRI1/BRI1.OMT'] = imgui.patch_bri(get('/BRI1/BRI1.OMT'), 'BRI1')
    new['/BRI2/BRI2.OMT'] = imgui.patch_bri(get('/BRI2/BRI2.OMT'), 'BRI2')
    imgui.preview(new['/BRI1/BRI1.OMT'], [1, 2, 4, 5, 6, 7, 8], os.path.join(PREVIEW, 'img_bri1.png'))
    imgui.preview(new['/BRI2/BRI2.OMT'], [2, 4, 5, 6, 7], os.path.join(PREVIEW, 'img_bri2.png'))
    imgui.preview(new['/TITLE/TITLE.OMT'], [29, 40, 57, 58, 59, 60, 61, 62, 63, 64] + list(range(69, 77)) + [78], os.path.join(PREVIEW, 'img_title.png'))
    imgui.preview(new['/TU/TU.OMT'], [10, 11, 13, 14, 15, 16, 19, 22], os.path.join(PREVIEW, 'img_tu.png'))
    # ---- 영어 UI 한글화 ----
    import uibuild as UB
    sets = UB.collect(); codes = UB.assign_codes(sets['0'] | sets['1'] | sets['2'] | sets['5'])
    print('음절 수', {m: len(s) for m, s in sets.items()}, '전체', len(codes))
    common, tabs = UB.build_common(get('/COMMON.OMT'), sets, codes)
    new['/COMMON.OMT'] = imgui.patch_common_btn(common)
    m5 = UB.m5_layout(sets['5'])
    blob, hooks, lab = UB.build_code(tabs, codes, m5)
    from omtlib import split_omt, join_omt, resize
    import imgui as IG
    for fn, h, chars in (('/BRI1/BRI1.OMT', 79, [c for c in m5 if c not in UB.M5_BRI2]), ('/BRI2/BRI2.OMT', 64, list('도착') + list(UB.M5_BRI2))):
        orig = get(fn); tims, tail = split_omt(new[fn]); t = tims[9]
        assert (t['x'], t['y']) == (832, 0)
        resize(t, h)
        raw = np.frombuffer(bytes(t['pix']), np.uint8).reshape(h, 128)
        a = np.zeros((h, 256), np.uint8); a[:, 0::2] = raw & 15; a[:, 1::2] = raw >> 4
        UB.m5_paint(a, m5, chars)
        t['pix'] = bytearray((a[:, 0::2] | (a[:, 1::2] << 4)).astype(np.uint8).tobytes())
        out = join_omt(tims, tail); assert len(out) <= (len(orig) + 2047) // 2048 * 2048, (fn, len(out))
        new[fn] = out
        Image.fromarray(a * 17).resize((768, h * 3), Image.NEAREST).save(os.path.join(PREVIEW, 'm5_' + fn[1:5] + '.png'))
    files = {'TITLE/TITLE.BIN': bytearray(get('/TITLE/TITLE.BIN')), 'TU/TU.BIN': bytearray(get('/TU/TU.BIN')),
             'SCPS_100.20': bytearray(get('/SCPS_100.20')),
             'BRI1/BRI1.BIN': bytearray(get('/BRI1/BRI1.BIN')), 'BRI2/BRI2.BIN': bytearray(get('/BRI2/BRI2.BIN'))}
    rep = UB.patch_strings(files, codes)
    UB.patch_eta(files, codes)
    for r in rep: print(' ', r)
    exe = files['SCPS_100.20']
    o = UB.exe_off(UB.CAVE); assert not any(exe[o:o + len(blob)]); exe[o:o + len(blob)] = blob
    for a, b in hooks.items(): exe[UB.exe_off(a):UB.exe_off(a) + len(b)] = b
    UB.title_widths(exe, codes)
    new['/SCPS_100.20'] = bytes(exe); new['/TITLE/TITLE.BIN'] = bytes(files['TITLE/TITLE.BIN']); new['/TU/TU.BIN'] = bytes(files['TU/TU.BIN'])
    new['/BRI1/BRI1.BIN'] = bytes(files['BRI1/BRI1.BIN']); new['/BRI2/BRI2.BIN'] = bytes(files['BRI2/BRI2.BIN'])
    print('cave', hex(UB.CAVE), '+', len(blob))
    src.f.close()
    if '--preview' in sys.argv: return
    shutil.copyfile(SRC, DST)
    from binpatch import patch_files
    patch_files(DST, new)
    for n in new: print('patched', n)
    with open(DST[:-4] + '.cue', 'w') as f:
        f.write('FILE "%s" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n' % os.path.basename(DST))

if __name__ == '__main__':
    main()
