"""msp430g2553.h + msp430g2553.cmd (CCS) ile simulator SYMBOLS tablosunu karsilastirir."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from msp430sim.cpu import SYMBOLS          # noqa: E402
from tools.hwcheck.ccs import ccs_root     # noqa: E402


def ti_symbols():
    inc = ccs_root() / 'ccs_base/msp430/include'
    out = {}
    for m in re.finditer(r'^\s*(\w+)\s*=\s*(0x[0-9A-Fa-f]+)\s*;', (inc / 'msp430g2553.cmd').read_text(), re.M):
        out[m[1]] = int(m[2], 16)
    defs = re.findall(r'^#define\s+(\w+)\s+(.+?)\s*(?:/\*.*)?$', (inc / 'msp430g2553.h').read_text(), re.M)
    for _ in range(4):                                   # takma adlar (TACTL -> TA0CTL) icin birkac tur
        for name, expr in defs:
            if name in out or name.startswith('__') or '(' in name:
                continue
            e = re.sub(r'\b(\w+)\b', lambda t: str(out[t[1]]) if t[1] in out else t[1], expr)
            e = re.sub(r'\b(0x[0-9A-Fa-f]+|\d+)[uUlL]+\b', r'\1', e)
            if re.fullmatch(r'[\s()0-9xA-Fa-f+\-*|&<>~]+', e):
                try:
                    out[name] = eval(e, {'__builtins__': {}}) & 0xFFFF
                except Exception:
                    pass
    return out


def main():
    if '--write' in sys.argv:
        write_table(Path(__file__).resolve().parents[2] / 'msp430sim' / 'g2553_symbols.py')
    ti = ti_symbols()
    bad = [(k, v, ti[k]) for k, v in SYMBOLS.items() if k in ti and ti[k] != v & 0xFFFF and not k.endswith('_VECTOR')]
    for k, v, t in bad:
        print(f'FARK {k}: sim={v:#06x} ti={t:#06x}')
    print(f'{len(SYMBOLS)} sembol, {len(bad)} farkli, TI\'de {len(ti)} sembol, simde olmayan: {len(set(ti) - set(SYMBOLS))}')
    return 1 if bad else 0


def write_table(path):
    ti = {k: v for k, v in sorted(ti_symbols().items()) if not k.endswith('_VECTOR')}
    lines = ['"""MSP430G2553 sembolleri (CCS msp430g2553.h + msp430g2553.cmd\'den uretildi: tools/hwcheck/symcheck.py --write).',
             '', '*_VECTOR adlari haric: simulator bunlari mutlak vektor adresi olarak tanimlar (.org RESET_VECTOR).', '"""',
             'TI_SYMBOLS = {']
    row = []
    for k, v in ti.items():
        row.append(f"'{k}': {v:#x},")
        if sum(len(x) + 1 for x in row) > 100:
            lines.append('    ' + ' '.join(row[:-1]))
            row = row[-1:]
    lines += ['    ' + ' '.join(row), '}', '']
    Path(path).write_text('\n'.join(lines))


if __name__ == '__main__':
    sys.exit(main())
