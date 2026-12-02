"""Code Composer Studio arac zinciri: cl430 ile derle/bagla, hex430 ile imaj cikar, DSS ile gercek kartta calistir."""
import glob
import json
import os
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).parent


def ccs_root():
    env = os.environ.get('MSP430SIM_CCS')
    cands = [env] if env else []
    cands += sorted(glob.glob('/Applications/ti/ccs*/ccs'), reverse=True)
    cands += sorted(glob.glob(os.path.expanduser('~/ti/ccs*/ccs')), reverse=True)
    cands += sorted(glob.glob('C:/ti/ccs*/ccs'), reverse=True)
    for c in cands:
        if c and Path(c, 'ccs_base').is_dir():
            return Path(c)
    raise FileNotFoundError('Code Composer Studio bulunamadi (MSP430SIM_CCS ile yolu verin)')


def _cgt(root):
    hits = sorted(root.glob('tools/compiler/ti-cgt-msp430_*/bin/cl430'), reverse=True)
    if not hits:
        raise FileNotFoundError('ti-cgt-msp430 derleyicisi bulunamadi')
    return hits[0].parent


def ti_build(src, workdir, name='prog'):
    """TI sozdizimli assembly'yi CCS ile ayni bayraklarla derler. -> (out_yolu, {adres: bytes})"""
    root = ccs_root()
    bin_ = _cgt(root)
    inc = root / 'ccs_base/msp430/include'
    work = Path(workdir)
    work.mkdir(parents=True, exist_ok=True)
    asm = work / f'{name}.asm'
    asm.write_text(src)
    common = ['-vmsp', '--code_model=small', '--data_model=small', '--use_hw_mpy=none',
              '--define=__MSP430G2553__', '--diag_wrap=off', '--display_error_number']
    run = lambda args: subprocess.run(args, cwd=work, capture_output=True, text=True)
    p = run([str(bin_ / 'cl430'), *common, f'--include_path={inc}', f'--include_path={bin_.parent / "include"}',
             '-c', asm.name])
    if p.returncode:
        raise RuntimeError(f'cl430 derleme hatasi ({name}):\n{p.stdout}{p.stderr}')
    out = work / f'{name}.out'
    p = run([str(bin_ / 'cl430'), *common, '-z', f'-m{name}.map', '--heap_size=0', '--stack_size=0',
             f'-i{inc}', f'-i{bin_.parent / "lib"}', '--entry_point=RESET', '-o', out.name,
             f'{name}.obj', str(inc / 'lnk_msp430g2553.cmd')])
    if p.returncode:
        raise RuntimeError(f'cl430 baglama hatasi ({name}):\n{p.stdout}{p.stderr}')
    txt = work / f'{name}.txt'
    p = run([str(bin_ / 'hex430'), '--ti_txt', out.name, '-o', txt.name])
    if p.returncode:
        raise RuntimeError(f'hex430 hatasi ({name}):\n{p.stdout}{p.stderr}')
    return out, parse_ti_txt(txt.read_text())


def parse_ti_txt(text):
    mem, addr = {}, 0
    for line in text.split():
        if line.startswith('@'):
            addr = int(line[1:], 16)
        elif line.lower() == 'q':
            break
        else:
            mem[addr] = int(line, 16)
            addr += 1
    return mem


def flat(image):
    """assemble() Result.image {baslangic: bytes} -> {adres: byte}"""
    return {a + i: b for a, d in image.items() for i, b in enumerate(d)}


def dss_run(jobs, workdir, ccxml=None, timeout=600):
    """jobs: [{name, out, halt, ram: [bas, son]}] -> {name: {regs, ram}} (tek DSS oturumunda)."""
    root = ccs_root()
    work = Path(workdir)
    ccxml = ccxml or HERE / 'MSP430G2553.ccxml'
    spec, res = work / 'jobs.json', work / 'results.json'
    spec.write_text(json.dumps(jobs))
    if res.exists():
        res.unlink()
    dss = root / 'ccs_base/scripting/bin' / ('dss.bat' if os.name == 'nt' else 'dss.sh')
    p = subprocess.run([str(dss), str(HERE / 'run_hw.js'), str(Path(ccxml).resolve()), str(spec), str(res)],
                       cwd=work, capture_output=True, text=True, timeout=timeout)
    if not res.exists():
        out = p.stdout + p.stderr
        m = re.search(r'Caused by: [\w.]+: (.+)', out)
        msg = m[1].strip() if m else out[-2000:]
        hint = ''
        if 'Interface Communication error' in out or 'Could not set device Vcc' in out:
            hint = ('\nCozum: USB kablosunu cikarip takin (yarida kesilen DSS oturumu eZ-FET\'i kilitler), CCS\'te acik '
                    'debug oturumu olmasin ve J101\'deki 3V3/GND jumper\'lari takili olsun.')
        raise RuntimeError(f'Kart baglantisi kurulamadi: {msg}{hint}')
    return json.loads(res.read_text())


def map_symbol(map_text, name):
    m = re.search(r'^[0-9a-fA-F]+\s+([0-9a-fA-F]+)\s+' + re.escape(name) + r'\s*$', map_text, re.M)
    return int(m[1], 16) if m else None
