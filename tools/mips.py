"""최소 MIPS(R3000) 어셈블러: 2패스, 라벨 지원"""
import struct, re
R = {n: i for i, n in enumerate(
    'zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra'.split())}
def r(x): return R[x.strip().lstrip('$')]
def imm(x, labels=None):
    x = x.strip()
    if labels is not None and x in labels: return labels[x]
    m = re.match(r'%(hi|lo)\((\w+)\)', x)
    if m:
        v = labels[m.group(2)] if m.group(2) in labels else int(m.group(2), 0)
        return ((v + 0x8000) >> 16) & 0xffff if m.group(1) == 'hi' else v & 0xffff
    return int(x, 0)
I = {'addiu': 9, 'slti': 10, 'sltiu': 11, 'andi': 12, 'ori': 13, 'lui': 15,
     'lb': 32, 'lh': 33, 'lw': 35, 'lbu': 36, 'lhu': 37, 'sb': 40, 'sh': 41, 'sw': 43}
RF = {'addu': 33, 'subu': 35, 'and': 36, 'or': 37, 'xor': 38, 'slt': 42, 'sltu': 43}
def assemble(src, base, ext=None):
    lines = []
    for ln in src.split('\n'):
        ln = ln.split('#')[0].strip()
        if not ln: continue
        while ':' in ln.split()[0] if ln else False:
            lab, ln = ln.split(':', 1); lines.append(('L', lab.strip())); ln = ln.strip()
            if not ln: break
        if ln: lines.append(('I', ln))
    labels = dict(ext or {}); pc = base
    for k, v in lines:
        if k == 'L': labels[v] = pc
        else: pc += 4 * (len(v.split(',')) if v.startswith('.word') else 1)
    out = b''; pc = base
    for k, v in lines:
        if k == 'L': continue
        op, _, args = v.partition(' ')
        a = [x.strip() for x in args.split(',')] if args else []
        def mem(s):
            m = re.match(r'(.*)\((\$?\w+)\)', s.strip()); off = m.group(1) or '0'
            return imm(off, labels) & 0xffff, r(m.group(2))
        if op == '.word':
            for x in a: out += struct.pack('<I', imm(x, labels) & 0xffffffff); pc += 4
            continue
        if op == 'nop': w = 0
        elif op in RF: w = (r(a[1]) << 21) | (r(a[2]) << 16) | (r(a[0]) << 11) | RF[op]
        elif op == 'move': w = (r(a[1]) << 21) | (r(a[0]) << 11) | 33
        elif op in ('sll', 'srl', 'sra'):
            w = (r(a[1]) << 16) | (r(a[0]) << 11) | ((imm(a[2]) & 31) << 6) | {'sll': 0, 'srl': 2, 'sra': 3}[op]
        elif op == 'jr': w = (r(a[0]) << 21) | 8
        elif op == 'jalr': w = (r(a[0]) << 21) | (31 << 11) | 9
        elif op == 'lui': w = (15 << 26) | (r(a[0]) << 16) | (imm(a[1], labels) & 0xffff)
        elif op in ('lb', 'lh', 'lw', 'lbu', 'lhu', 'sb', 'sh', 'sw'):
            o, b = mem(a[1]); w = (I[op] << 26) | (b << 21) | (r(a[0]) << 16) | o
        elif op in I: w = (I[op] << 26) | (r(a[1]) << 21) | (r(a[0]) << 16) | (imm(a[2], labels) & 0xffff)
        elif op in ('j', 'jal'): w = ((2 if op == 'j' else 3) << 26) | ((imm(a[0], labels) >> 2) & 0x3ffffff)
        elif op in ('beq', 'bne'):
            off = ((imm(a[2], labels) - pc - 4) >> 2) & 0xffff
            w = ((4 if op == 'beq' else 5) << 26) | (r(a[0]) << 21) | (r(a[1]) << 16) | off
        elif op in ('beqz', 'bnez'):
            off = ((imm(a[1], labels) - pc - 4) >> 2) & 0xffff
            w = ((4 if op == 'beqz' else 5) << 26) | (r(a[0]) << 21) | off
        elif op in ('bltz', 'bgez'):
            off = ((imm(a[1], labels) - pc - 4) >> 2) & 0xffff
            w = (1 << 26) | (r(a[0]) << 21) | ((0 if op == 'bltz' else 1) << 16) | off
        else: raise ValueError(v)
        out += struct.pack('<I', w); pc += 4
    return out, labels
