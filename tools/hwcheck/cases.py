"""Gercek kartta ve simulatorde ayni calisacak test programlari (TI/CCS sozdizimi; simulator assembler'i da okur).

Her program sonuclari R15 isaretcisiyle RAM'e (0x0200'den itibaren) yazar ve `DONE jmp DONE` ile durur.
"""
import random
import zlib

HDR = '''        .cdecls C,LIST,"msp430.h"
        .def    RESET
        .text
        .retain
        .retainrefs
RESET   mov.w   #WDTPW|WDTHOLD,&WDTCTL
        mov.w   #0x0400,SP
        mov.w   #0x0200,R15
'''
FTR = '''DONE    jmp     DONE
        nop
        .sect   ".reset"
        .short  RESET
        .end
'''
RAM_END = 0x03C0                       # ustu yigin icin bos
MAX_CASES = (RAM_END - 0x200) // 4

WORDS = [0x0000, 0x0001, 0x7FFF, 0x8000, 0xFFFF, 0x1234, 0x8001, 0x5555, 0xAAAA, 0x0999, 0x9999, 0x00FF,
         0xFF00, 0x7F7F, 0x0F0F, 0x00AF, 0x0080, 0x0081, 0x4321, 0xFFFE]
SRS = [0x000, 0x107, 0x001, 0x106]
FMT1 = ['mov', 'add', 'addc', 'sub', 'subc', 'cmp', 'dadd', 'bit', 'bic', 'bis', 'xor', 'and']
FMT2 = [('rra', True), ('rrc', True), ('swpb', False), ('sxt', False)]


def _pairs(n, seed):
    r = random.Random(seed)
    edge = [(0x7FFF, 0x0001), (0x8000, 0xFFFF), (0xFFFF, 0x0001), (0x0000, 0x0000), (0x0001, 0x0001),
            (0x0080, 0x007F), (0x0099, 0x0001), (0x9999, 0x0001), (0x00AF, 0x0055), (0xFFFF, 0xFFFF)]
    return edge + [(r.choice(WORDS + [r.randrange(0x10000)]), r.choice(WORDS + [r.randrange(0x10000)]))
                   for _ in range(n - len(edge))]


def alu_cases():
    """(etiket, kod) listesi; her durum 2 kelime yazar: sonuc, SR."""
    out, k = [], 0
    for op in FMT1:
        for bw in ('', '.b'):
            for s, d in _pairs(12, zlib.crc32((op + bw).encode())):
                sr = SRS[k % 4]
                k += 1
                out.append((f'{op}{bw} {s:#06x},{d:#06x} sr={sr:#x}',
                            f'''        mov.w   #{s:#06x},R4
        mov.w   #{d:#06x},R5
        mov.w   #{sr:#x},SR
        {op}{bw:<5} R4,R5
        mov.w   SR,R6
        mov.w   R5,0(R15)
        mov.w   R6,2(R15)
        add.w   #4,R15
'''))
    for op, has_b in FMT2:
        for bw in (('', '.b') if has_b else ('',)):
            for i, d in enumerate(WORDS):
                sr = SRS[i % 4]
                out.append((f'{op}{bw} {d:#06x} sr={sr:#x}',
                            f'''        mov.w   #{d:#06x},R5
        mov.w   #{sr:#x},SR
        {op}{bw:<5} R5
        mov.w   SR,R6
        mov.w   R5,0(R15)
        mov.w   R6,2(R15)
        add.w   #4,R15
'''))
    return out


def alu_programs():
    cases = alu_cases()
    progs = []
    for i in range(0, len(cases), MAX_CASES):
        chunk = cases[i:i + MAX_CASES]
        progs.append((f'alu{i // MAX_CASES}', HDR + ''.join(c for _, c in chunk) + FTR,
                      [lbl for lbl, _ in chunk for _ in (0, 1)]))
    return progs


def _flagname(f):
    return ''.join(n for b, n in ((0x100, 'V'), (4, 'N'), (2, 'Z'), (1, 'C')) if f & b) or '-'


def jumps_program():
    body, labels = '', []
    jumps = ['jne', 'jeq', 'jnc', 'jc', 'jn', 'jge', 'jl', 'jmp']
    for f in range(16):
        sr = (f & 7) | (0x100 if f & 8 else 0)
        body += f'        mov.w   #{sr:#x},SR\n        clr.w   R6\n'
        for i, j in enumerate(jumps):
            body += f'        {j:<7} J{f}_{i}\n        bis.w   #{1 << i},R6\nJ{f}_{i}\n'
        body += '        mov.w   R6,0(R15)\n        incd.w  R15\n'
        labels.append(f'alinmayan-atlamalar SR={_flagname(sr)}')
    return 'jumps', HDR + body + FTR, labels


def modes_program():
    """Adresleme modlari, yigin, CALL/RETI ve byte/kelime yan etkileri."""
    S = []   # (etiket, kod) - her kod tam olarak bir kelime yazar (0(R15), incd R15 dahil)

    def rec(lbl, code, val='R5'):
        S.append((lbl, code + f'        mov.w   {val},0(R15)\n        incd.w  R15\n'))

    pre = '        mov.w   #0x1234,&0x03E0\n        mov.w   #0x5678,&0x03E2\n        mov.w   #0x9ABC,&0x03E4\n'
    S.append(('-', pre.replace('\n', '\n', 1) + '        mov.w   #0,0(R15)\n        incd.w  R15\n'))
    rec('@R4+ kelime: R4 artisi', '        mov.w   #0x03E0,R4\n        mov.w   @R4+,R5\n        mov.w   R4,R5\n')
    rec('@R4+ byte: R4 artisi', '        mov.w   #0x03E0,R4\n        mov.b   @R4+,R5\n        mov.w   R4,R5\n')
    rec('@R4+ byte: deger', '        mov.w   #0x03E1,R4\n        mov.w   #0xFFFF,R5\n        mov.b   @R4+,R5\n')
    rec('@SP+ byte: SP artisi', '        mov.w   SP,R7\n        push.w  #0xA5C3\n        mov.b   @SP+,R5\n'
        '        mov.w   R7,R8\n        sub.w   SP,R8\n        mov.w   R7,SP\n', 'R8')
    rec('indeksli kaynak', '        mov.w   #0x03E0,R4\n        mov.w   2(R4),R5\n')
    rec('indeksli hedef byte', '        mov.w   #0x03E0,R4\n        mov.b   #0x77,3(R4)\n        mov.w   &0x03E2,R5\n')
    rec('mutlak kaynak byte', '        mov.b   &0x03E5,R5\n')
    rec('sembolik kaynak', '        mov.w   SYMW,R5\n')
    rec('sembolik hedef', '        mov.w   #0x4242,&0x03E6\n        mov.w   #0x0BAD,&0x03E6\n        mov.w   &0x03E6,R5\n')
    rec('@R4 dolayli', '        mov.w   #0x03E4,R4\n        mov.w   @R4,R5\n')
    rec('CG #-1 byte', '        mov.w   #0x1234,R5\n        mov.b   #-1,R5\n')
    rec('CG #8 byte bellege', '        mov.w   #0xFFFF,&0x03E8\n        mov.b   #8,&0x03E8\n        mov.w   &0x03E8,R5\n')
    rec('#2 + #4 + #8 + #1 + #0', '        mov.w   #2,R5\n        add.w   #4,R5\n        add.w   #8,R5\n'
        '        add.w   #1,R5\n        add.w   #0,R5\n')
    rec('PUSH SP degeri', '        mov.w   SP,R7\n        push.w  SP\n        mov.w   @SP,R5\n        sub.w   R7,R5\n'
        '        mov.w   R7,SP\n')
    rec('PUSH @SP degeri', '        mov.w   SP,R7\n        mov.w   #0xC0DE,-4(SP)\n        push.w  #0x1357\n        push.w  @SP\n        mov.w   @SP,R5\n'
        '        mov.w   R7,SP\n')
    rec('PUSH 2(SP) degeri', '        mov.w   SP,R7\n        push.w  #0x2468\n        push.w  #0x1357\n        push.w  2(SP)\n'
        '        mov.w   @SP,R5\n        mov.w   R7,SP\n')
    rec('PUSH.B bellek', '        mov.w   SP,R7\n        push.b  &0x03E3\n        mov.w   @SP,R5\n        mov.w   R7,SP\n')
    rec('PUSH #4', '        mov.w   SP,R7\n        push.w  #4\n        mov.w   @SP,R5\n        mov.w   R7,SP\n')
    rec('PUSH #8', '        mov.w   SP,R7\n        push.w  #8\n        mov.w   @SP,R5\n        mov.w   R7,SP\n')
    rec('PUSH @R4+ artis', '        mov.w   SP,R7\n        mov.w   #0x03E0,R4\n        push.w  @R4+\n'
        '        mov.w   R4,R5\n        mov.w   R7,SP\n')
    rec('CALL #lbl donus adresi', '        mov.w   SP,R7\n        call    #SUB1\nRET1\n        mov.w   R7,SP\n'
        '        mov.w   R9,R5\n        sub.w   #RET1,R5\n')
    rec('CALL R4', '        mov.w   #SUB2,R4\n        call    R4\n', 'R10')
    rec('CALL @R4', '        mov.w   #0x03EA,R4\n        mov.w   #SUB2,0(R4)\n        call    @R4\n', 'R10')
    rec('CALL @R4+ artis', '        mov.w   #0x03EA,R4\n        call    @R4+\n        mov.w   R4,R5\n')
    rec('CALL 0(R4)', '        mov.w   #0x03E8,R4\n        mov.w   #SUB3,2(R4)\n        call    2(R4)\n', 'R10')
    rec('CALL &abs', '        mov.w   #SUB2,&0x03EC\n        call    &0x03EC\n', 'R10')
    rec('RETI SR geri yukleme', '        mov.w   SP,R7\n        push.w  #RETI1\n        push.w  #0x0107\n        reti\n'
        'RETI1   mov.w   SR,R5\n        mov.w   R7,SP\n        mov.w   #0,SR\n')
    rec('SXT bellek', '        mov.w   #0x0080,&0x03EE\n        sxt     &0x03EE\n        mov.w   &0x03EE,R5\n')
    rec('RRA.B bellek ust byte', '        mov.w   #0x8181,&0x03EE\n        rra.b   &0x03EE\n        mov.w   &0x03EE,R5\n')
    rec('SWPB bellek', '        mov.w   #0x1234,&0x03EE\n        swpb    &0x03EE\n        mov.w   &0x03EE,R5\n')
    rec('ADD.B bellek ust byte korunur', '        mov.w   #0x12FF,&0x03EE\n        add.b   #1,&0x03EE\n'
        '        mov.w   SR,R6\n        mov.w   &0x03EE,R5\n')
    rec('ADD.B bellek SR', '        mov.w   #0x12FF,&0x03EE\n        add.b   #1,&0x03EE\n        mov.w   SR,R5\n')
    rec('MOV.B R -> bellek tek adres', '        mov.w   #0xAAAA,&0x03EE\n        mov.w   #0x1255,R4\n'
        '        mov.b   R4,&0x03EF\n        mov.w   &0x03EE,R5\n')
    rec('DADD.B gecersiz BCD', '        mov.w   #0,SR\n        mov.w   #0x00FF,R5\n        dadd.b  #0x0F,R5\n')
    rec('DADD gecersiz BCD SR', '        mov.w   #0,SR\n        mov.w   #0x00FF,R5\n        dadd.b  #0x0F,R5\n'
        '        mov.w   SR,R5\n')
    rec('DADD #-1 kelime', '        mov.w   #0,SR\n        mov.w   #0x1234,R5\n        dadd.w  #-1,R5\n')
    rec('BIT bellek -> SR', '        mov.w   #0x8000,&0x03EE\n        mov.w   #0x0100,SR\n        bit.w   #0x8000,&0x03EE\n'
        '        mov.w   SR,R5\n')
    rec('XOR V bayragi', '        mov.w   #0,SR\n        mov.w   #0x8000,R5\n        xor.w   #0x8001,R5\n        mov.w   SR,R5\n')
    rec('ADD PC-goreli (sembolik) tablo', '        mov.w   #2,R4\n        mov.w   TBL(R4),R5\n')
    rec('MOV @PC (imm sonrasi)', '        mov.w   @PC,R5\n        jmp     IMM1\n        .word   0xBEEF\nIMM1\n', 'R5')
    rec('BR #lbl', '        mov.w   #0,R5\n        br      #BR1\n        mov.w   #0xDEAD,R5\nBR1\n')
    rec('SR byte yazma ust byte', '        mov.w   #0x0100,SR\n        mov.b   #0x03,SR\n        mov.w   SR,R5\n        mov.w   #0,SR\n')
    body = ''.join(c for _, c in S)
    tail = '''        jmp     DONE
SUB1    mov.w   @SP,R9
        ret
SUB2    mov.w   #0x5B2,R10
        ret
SUB3    mov.w   #0x5B3,R10
        ret
SYMW    .word   0x7E57
TBL     .word   0x1111,0x2222,0x3333
'''
    return 'modes', HDR + body + tail + FTR, [l for l, _ in S]


CYCLE_INSNS = [
    ('mov R4,R5', '', 'mov.w R4,R5'), ('mov #5,R5', '', 'mov.w #5,R5'), ('mov #0x1234,R5', '', 'mov.w #0x1234,R5'),
    ('mov @R4,R5', 'mov.w #0x03E0,R4', 'mov.w @R4,R5'), ('mov @R4+,R5', 'mov.w #0x03E0,R4', 'mov.w @R4+,R5'),
    ('mov 2(R4),R5', 'mov.w #0x03E0,R4', 'mov.w 2(R4),R5'), ('mov &abs,R5', '', 'mov.w &0x03E0,R5'),
    ('mov R5,0(R4)', 'mov.w #0x03E0,R4', 'mov.w R5,0(R4)'), ('mov R5,&abs', '', 'mov.w R5,&0x03E0'),
    ('mov #0x1234,&abs', '', 'mov.w #0x1234,&0x03E0'), ('mov @R4,&abs', 'mov.w #0x03E2,R4', 'mov.w @R4,&0x03E0'),
    ('mov 2(R4),4(R4)', 'mov.w #0x03E0,R4', 'mov.w 2(R4),4(R4)'), ('add #1,&abs (CG)', '', 'add.w #1,&0x03E0'),
    ('add R4,PC (0)', 'clr.w R4', 'add.w R4,PC'), ('cmp R4,R5', '', 'cmp.w R4,R5'),
    ('bit #8,&abs', '', 'bit.w #8,&0x03E0'), ('rra R5', '', 'rra.w R5'), ('rra @R4', 'mov.w #0x03E0,R4', 'rra.w @R4'),
    ('rra @R4+', 'mov.w #0x03E0,R4', 'rra.w @R4+'), ('rra 0(R4)', 'mov.w #0x03E0,R4', 'rra.w 0(R4)'),
    ('swpb &abs', '', 'swpb &0x03E0'), ('sxt R5', '', 'sxt R5'),
    ('push R5 + pop', '', 'push.w R5'), ('push #0x1234', '', 'push.w #0x1234'), ('push #4', '', 'push.w #4'),
    ('push #0 (CG)', '', 'push.w #0'), ('push #1 (CG)', '', 'push.w #1'), ('push #2 (CG)', '', 'push.w #2'),
    ('push #-1 (CG)', '', 'push.w #-1'), ('push.b R5', '', 'push.b R5'), ('push @R4+', 'mov.w #0x03E0,R4', 'push.w @R4+'),
    ('push &abs', '', 'push.w &0x03E0'), ('call @R4+ (+ret)', 'mov.w #0x03E0,R4\n mov.w #CSUB,0(R4)', 'call @R4+'),
    ('mov @R4,PC (br)', 'mov.w #0x03E0,R4\n mov.w #BRT,0(R4)', 'br @R4\nBRT'), ('mov #lbl,PC (br)', '', 'br #BRT2\nBRT2'),
    ('add.b R4,R5', '', 'add.b R4,R5'), ('mov.b #0x12,&abs', '', 'mov.b #0x12,&0x03E0'), ('dadd R4,R5', '', 'dadd.w R4,R5'),
    ('push @R4', 'mov.w #0x03E0,R4', 'push.w @R4'), ('push 0(R4)', 'mov.w #0x03E0,R4', 'push.w 0(R4)'),
    ('pop R5 (mov @SP+)', 'push.w #0', 'pop.w R5'),
    ('jmp $+2', '', 'jmp $+2'), ('jne alinmaz', 'clr.w R5', 'jne $+2'),
    ('call #SUBR (+ret)', '', 'call #CSUB'), ('call R4 (+ret)', 'mov.w #CSUB,R4', 'call R4'),
    ('call @R4 (+ret)', 'mov.w #0x03E0,R4\n mov.w #CSUB,0(R4)', 'call @R4'),
    ('call 0(R4) (+ret)', 'mov.w #0x03E0,R4\n mov.w #CSUB,0(R4)', 'call 0(R4)'),
    ('call &abs (+ret)', 'mov.w #CSUB,&0x03E0', 'call &0x03E0'),
    ('reti', 'push.w #RT1\n push.w #0', 'reti\nRT1'),
    ('nop', '', 'nop'),
]


def cycles_program():
    """Her komutun cycle sayisi: SMCLK=MCLK ile surekli sayan Timer_A'nin TAR farki (bos olcum cikarilir)."""
    body = '''        mov.w   #TASSEL_2|MC_2|TACLR,&TACTL
'''
    labels = []
    for lbl, setup, insn in [('BOS (referans)', '', '')] + CYCLE_INSNS:
        s = '\n'.join('        ' + l.strip() for l in setup.split('\n') if l.strip())
        body += (s + '\n' if s else '') + '        mov.w   &TAR,R10\n' + (f'        {insn}\n' if insn else '') + \
            '        mov.w   &TAR,R11\n        mov.w   #0x0400,SP\n        sub.w   R10,R11\n' \
            '        mov.w   R11,0(R15)\n        incd.w  R15\n'
        labels.append(lbl)
    body += '        jmp     DONE\nCSUB    ret\n'
    return 'cycles', HDR + body + FTR, labels


RESET_REGS = [('P1DIR', 'b'), ('P1SEL', 'b'), ('P1SEL2', 'b'), ('P1REN', 'b'), ('P1IE', 'b'), ('P1IFG', 'b'),
              ('P2DIR', 'b'), ('P2SEL', 'b'), ('P2SEL2', 'b'), ('P2REN', 'b'), ('P2IE', 'b'),
              ('DCOCTL', 'b'), ('BCSCTL1', 'b'), ('BCSCTL2', 'b'), ('BCSCTL3', 'b'), ('IE2', 'b'),
              ('IFG2', 'b'), ('UCA0CTL0', 'b'), ('UCA0CTL1', 'b'), ('UCA0BR0', 'b'), ('UCA0MCTL', 'b'),
              ('UCA0STAT', 'b'), ('TACTL', 'w'), ('TACCTL0', 'w'), ('TACCR0', 'w'), ('WDTCTL', 'w')]


def reset_program():
    """PUC sonrasi register degerleri + G2ET kartinda P1.3 (S1) pull-up var mi, P1OUT->P1IFG kenar algilama."""
    body = HDR.replace('RESET   mov.w   #WDTPW|WDTHOLD,&WDTCTL\n', 'RESET   mov.w   &WDTCTL,&0x03F0\n'
                       '        mov.w   #WDTPW|WDTHOLD,&WDTCTL\n')
    labels = ['WDTCTL (reset ani)']
    body += '        mov.w   &0x03F0,0(R15)\n        incd.w  R15\n'
    for name, size in RESET_REGS:
        body += (f'        mov.b   &{name},R5\n' if size == 'b' else f'        mov.w   &{name},R5\n') + \
            '        mov.w   R5,0(R15)\n        incd.w  R15\n'
        labels.append(name)
    extra = [
        ('P1IN & BIT3 (S1 birakili, PxREN=0)', '        mov.b   #0,&P1DIR\n        mov.b   #0,&P1REN\n'
         '        mov.w   #200,R5\nW1      dec.w   R5\n        jnz     W1\n        mov.b   &P1IN,R5\n        and.w   #BIT3,R5\n'),
        ('P1IN & BIT3 (PxREN pull-down)', '        bic.b   #BIT3,&P1OUT\n        bis.b   #BIT3,&P1REN\n'
         '        mov.w   #200,R5\nW2      dec.w   R5\n        jnz     W2\n        mov.b   &P1IN,R5\n        and.w   #BIT3,R5\n'
         '        bic.b   #BIT3,&P1REN\n'),
        ('P1IFG: cikis pini 0->1 (IES=0)', '        mov.b   #0,&P1IE\n        bis.b   #BIT0,&P1DIR\n        bic.b   #BIT0,&P1OUT\n'
         '        bic.b   #BIT0,&P1IES\n        mov.b   #0,&P1IFG\n        bis.b   #BIT0,&P1OUT\n        mov.b   &P1IFG,R5\n'
         '        and.w   #BIT0,R5\n'),
        ('P1IES 1->0, pin=1: P1IFG', '        bis.b   #BIT0,&P1DIR\n        bis.b   #BIT0,&P1OUT\n        bis.b   #BIT0,&P1IES\n'
         '        mov.b   #0,&P1IFG\n        bic.b   #BIT0,&P1IES\n        mov.b   &P1IFG,R5\n        and.w   #BIT0,R5\n'),
        ('P1IES 0->1, pin=1: P1IFG', '        mov.b   #0,&P1IFG\n        bis.b   #BIT0,&P1IES\n        mov.b   &P1IFG,R5\n'
         '        and.w   #BIT0,R5\n'),
        ('P1IES 1->0, pin=0: P1IFG', '        bic.b   #BIT0,&P1OUT\n        mov.b   #0,&P1IFG\n        bic.b   #BIT0,&P1IES\n'
         '        mov.b   &P1IFG,R5\n        and.w   #BIT0,R5\n'),
        ('P1IES 0->1, pin=0: P1IFG', '        mov.b   #0,&P1IFG\n        bis.b   #BIT0,&P1IES\n        mov.b   &P1IFG,R5\n'
         '        and.w   #BIT0,R5\n        bic.b   #BIT0,&P1IES\n        mov.b   #0,&P1IFG\n'),
        ('P1IFG: yazilimla set', '        mov.b   #0,&P1IFG\n        bis.b   #BIT4,&P1IFG\n        mov.b   &P1IFG,R5\n'),
        ('P1IN cikis pinini okur', '        bis.b   #BIT6,&P1DIR\n        bis.b   #BIT6,&P1OUT\n        mov.b   &P1IN,R5\n'
         '        and.w   #BIT6,R5\n        bic.b   #BIT0|BIT6,&P1OUT\n'),
        ('TAIV bos', '        mov.w   #0,&TACTL\n        mov.w   &TAIV,R5\n'),
        ('TACTL TACLR okunur mu', '        mov.w   #TASSEL_2|TACLR,&TACTL\n        mov.w   &TACTL,R5\n'),
        ('WDTCTL hold okuma', '        mov.w   &WDTCTL,R5\n'),
        ('IFG1 & ~reset bayraklari', '        mov.b   &IFG1,R5\n        and.w   #WDTIFG|NMIIFG,R5\n'),
        ('IE1 belgelenmis bitler', '        mov.b   &IE1,R5\n        and.w   #WDTIE|OFIE|NMIIE|ACCVIE,R5\n'),
        ('UCA0CTL1 UCSWRST yazma', '        mov.b   #UCSSEL_2|UCSWRST,&UCA0CTL1\n        mov.b   &UCA0CTL1,R5\n'),
    ]
    for lbl, code in extra:
        body += code + '        mov.w   R5,0(R15)\n        incd.w  R15\n'
        labels.append(lbl)
    return 'reset', body + FTR, labels


def irq_program():
    """Kesme gecikmesi/sirasi: Timer_A CCR0 (LPM0'dan ve aktif donguden), TAIV, yazilim P1 kesmesi, EINT sonrasi komut."""
    st = lambda *regs: ''.join(f'        mov.w   {r},{2 * i}(R15)\n' for i, r in enumerate(regs)) + \
        f'        add.w   #{2 * len(regs)},R15\n'
    body = f'''        clr.w   R9
        mov.w   #50,&TACCR0
        mov.w   #CCIE,&TACCTL0
        mov.w   #TASSEL_2|MC_1|TACLR,&TACTL
        bis.w   #GIE|CPUOFF,SR
        mov.w   #0,&TACTL
        mov.w   #0,&TACCTL0
{st('R10', 'R11', 'R12')}        clr.w   R9
        mov.w   #40,&TACCR0
        mov.w   #CCIE,&TACCTL0
        mov.w   #TASSEL_2|MC_1|TACLR,&TACTL
        eint
W2      tst.w   R9
        jz      W2
        dint
        nop
        mov.w   #0,&TACTL
        mov.w   #0,&TACCTL0
{st('R10', 'R11', 'R12')}        clr.w   R9
        clr.w   R14
        mov.b   #0,&P1IES
        mov.b   #BIT4,&P1IE
        bis.b   #BIT4,&P1IFG
        eint
        mov.w   #1,R14
        mov.w   #2,R14
        dint
        nop
        mov.b   #0,&P1IE
{st('R9', 'R13', 'R12')}        clr.w   R9
        mov.w   #30,&TACCR1
        mov.w   #CCIE,&TACCTL1
        mov.w   #TASSEL_2|MC_2|TACLR,&TACTL
        eint
W4      tst.w   R9
        jz      W4
        dint
        nop
        mov.w   #0,&TACTL
        mov.w   #0,&TACCTL1
{st('R13', 'R14', 'R10')}        jmp     DONE
TA0ISR  mov.w   &TAR,R10
        mov.w   SR,R11
        mov.w   @SP,R12
        bic.w   #CPUOFF,0(SP)
        inc.w   R9
        reti
TA1ISR  mov.w   &TAIV,R13
        mov.w   &TAIV,R14
        mov.w   &TAR,R10
        inc.w   R9
        reti
P1ISR   mov.b   &P1IFG,R13
        and.w   #BIT4,R13
        mov.w   R14,R12
        bic.b   #BIT4,&P1IFG
        inc.w   R9
        reti
'''
    vec = '''        .sect   ".int09"
        .short  TA0ISR
        .sect   ".int08"
        .short  TA1ISR
        .sect   ".int02"
        .short  P1ISR
'''
    labels = ['CCR0 LPM0: ISR girisinde TAR', 'CCR0 LPM0: ISR icinde SR', 'CCR0 LPM0: yigindaki SR',
              'CCR0 aktif: ISR girisinde TAR', 'CCR0 aktif: ISR icinde SR', 'CCR0 aktif: yigindaki SR',
              'P1 yazilim kesmesi: ISR sayisi', 'P1 ISR icinde P1IFG & BIT4', 'EINT sonrasi komut ISR oncesi calisti mi (R14)',
              'TAIV 1. okuma (CCR1)', 'TAIV 2. okuma', 'CCR1 ISR icinde TAR']
    return 'irq', HDR + body + FTR.replace('        .sect   ".reset"', vec + '        .sect   ".reset"'), labels


def all_programs():
    return [*alu_programs(), jumps_program(), modes_program(), cycles_program(), reset_program(), irq_program()]
