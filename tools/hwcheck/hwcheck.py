"""Simulatoru gercek MSP430G2553 (LaunchPad + CCS) ile karsilastirir.

1) Kodlama: her test programi hem simulator assembler'i hem TI cl430 ile derlenir, byte byte karsilastirilir.
2) Calisma: TI imaji DSS ile karta yuklenir, DONE'a kadar calistirilir, RAM'deki sonuclar simulatorle karsilastirilir.
3) --save: kart sonuclari tests/hw_golden.json'a yazilir (kart takili degilken unittest bunlarla dogrular).

Kullanim:  python3 tools/hwcheck/hwcheck.py [--no-hw] [--save] [--only alu0,modes]
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from msp430sim.asm import assemble          # noqa: E402
from msp430sim.cpu import MSP430            # noqa: E402
from tools.hwcheck import cases, ccs        # noqa: E402

GOLDEN = ROOT / 'tests' / 'hw_golden.json'


def sim_run(image, halt):
    cpu = MSP430()
    cpu.load(image)
    why = cpu.run(2_000_000)
    if why != 'halt' or cpu.r[0] != halt:
        raise RuntimeError(f'simulator DONE\'a ulasmadi: {why} PC=0x{cpu.r[0]:04X} {cpu.log[-3:]}')
    return cpu


def words(ram, n):
    return [ram[2 * i] | ram[2 * i + 1] << 8 for i in range(n)]


def main():
    sys.stdout.reconfigure(line_buffering=True)     # ilerleme boru/yakalanan cikista da aninda gorunsun
    ap = argparse.ArgumentParser()
    ap.add_argument('--no-hw', action='store_true', help='sadece kodlama karsilastirmasi')
    ap.add_argument('--save', action='store_true', help='kart sonuclarini tests/hw_golden.json olarak kaydet')
    ap.add_argument('--only', help='virgulle program adlari')
    ap.add_argument('--work', default=None)
    a = ap.parse_args()
    work = Path(a.work or tempfile.mkdtemp(prefix='msp430hw_'))
    progs = cases.all_programs()
    if a.only:
        progs = [p for p in progs if p[0] in a.only.split(',')]
    built, bad = [], 0
    for name, src, labels in progs:
        r = assemble(src)
        if r.errors:
            print(f'[{name}] simulator assembler hatalari: {r.errors[:5]}')
            bad += 1
            continue
        out, ti = ccs.ti_build(src, work, name)
        mine = ccs.flat(r.image)
        diff = sorted(a_ for a_ in mine if mine[a_] != ti.get(a_))   # TI'nin ekledigi trap ISR/vektorler haric
        if diff:
            bad += 1
            print(f'[{name}] KODLAMA FARKI ({len(diff)} byte):')
            shown = set()
            for addr in diff:
                for la, data, no, text in r.listing:
                    if la <= addr < la + len(data) and no not in shown:
                        shown.add(no)
                        tb = bytes(ti.get(la + i, 0xFF) for i in range(len(data)))
                        print(f'   {la:04X}  sim={data.hex(" ")}  ti={tb.hex(" ")}   {text}')
                if len(shown) > 12:
                    break
        else:
            print(f'[{name}] kodlama TI ile ayni ({len(mine)} byte)')
        halt = r.symbols['DONE']
        assert ccs.map_symbol((work / f'{name}.map').read_text(), 'DONE') in (None, halt)
        built.append((name, src, labels, r, str(out), halt))
    if a.no_hw:
        return 1 if bad else 0
    jobs = [dict(name=n, out=o, halt=h, ram=[0x200, 0x400]) for n, _, _, _, o, h in built]
    print(f'DSS: {len(jobs)} program karta yukleniyor ...')
    hw = ccs.dss_run(jobs, work)
    golden = json.loads(GOLDEN.read_text()) if GOLDEN.exists() else {}
    for name, src, labels, r, _, halt in built:
        res = hw.get(name, {})
        if 'error' in res or 'ram' not in res:
            print(f'[{name}] kart hatasi: {res.get("error")}')
            bad += 1
            continue
        n = len(labels)
        if res['regs']['PC'] != halt or res['regs']['R15'] != 0x200 + 2 * n:
            print(f'[{name}] kart DONE\'a beklenen durumda ulasmadi: PC={res["regs"]["PC"]:#x} R15={res["regs"]["R15"]:#x}')
            bad += 1
            continue
        hwv = words(res['ram'], n)
        cpu = sim_run(r.image, halt)
        simv = [cpu.mem.rw(0x200 + 2 * i) for i in range(n)]
        mism = [(i, labels[i], simv[i], hwv[i]) for i in range(n) if simv[i] != hwv[i]]
        print(f'[{name}] {n - len(mism)}/{n} kelime kartla ayni')
        for i, lbl, s, h in mism[:40]:
            print(f'   #{i:3d} {lbl:<42} sim={s:04X} kart={h:04X}')
        bad += bool(mism)
        golden[name] = dict(labels=labels, words=hwv)
    if a.save:
        GOLDEN.write_text(json.dumps(golden, indent=1) + '\n')
        print(f'kaydedildi: {GOLDEN}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
