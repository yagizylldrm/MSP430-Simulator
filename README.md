# MSP430 Simulator (G2553) — kart gerektirmez

MARS tarzı masaüstü simülatör: assembly yaz → Assemble (F3) → Run (F5) / Step (F7). Saf Python + Tkinter, harici bağımlılık yok.

## Hızlı Başlangıç

En kolay yol — tek komutla çalıştırın (Tkinter destekli Python otomatik algılanır):

```bash
./run.sh                                    # veya: python3 run.py
```

### Diğer Kullanım Seçenekleri

```bash
python3 run.py msp430sim/examples/fib.asm   # Belirtilen dosyayı açarak GUI başlatır
python3 run.py --cli msp430sim/examples/fib.asm # GUI olmadan terminalde simüle eder
python3 run.py --assemble msp430sim/examples/fib.asm # Yalnızca derler ve blokları listeler

# Paket olarak kurmak isterseniz:
pip install -e .
msp430sim                                   # Global komut

# Testleri çalıştırmak için:
python3 -m unittest discover -s tests
```

## Neler var
- MSP430 (non-X) komut seti, tüm adresleme modları, constant generator, gerçek cycle sayımı, kesmeler, LPM.
- G2553 çevre birimleri: P1/P2 (LED/buton, kenar kesmesi), Timer_A0 (stop/up/continuous/up-down, CCR0/CCR1/CCR2/TAIV), WDT (reset ve interval), UART (UCA0, TX/RX + kesmeler).
- GUI: editör, listing + breakpoint (Execute sekmesinde çift tık), register/flag/cycle paneli, bellek görüntüleyici, I/O paneli (P1.3 = S1 butonu), alt panelde MSP-EXP430G2ET LaunchPad 3D kart sekmesi (F4 / Görünüm menüsü: fareyle döndür, J1/J2 üzerinde 16 GPIO pininin canlı seviyesi/yönü, D1 (P1.0) / D2 (P1.6) / RGB D3 LED'leri, tıklanabilir S1 (P1.3) ve S2 (reset)), UART konsolu, hata listesi (çift tık satıra gider).

## Sözdizimi
`label:`, `;` veya `//` yorum, `MOV.B #1, &P1OUT`, emulated komutlar (NOP RET POP BR CLR INC DEC TST INV RLA ADC SBC EINT DINT ...).
Direktifler: `.org .word .byte .ascii .asciz .space .align .equ`. CCS `msp430g2553.h`'deki tüm semboller hazır (`P1OUT`, `WDTCTL`, `TASSEL_2`, `UCBRS_1`, `__STACK_END` ...); `.end`, `.ref` desteklenir. `*_VECTOR` adları CCS'teki indeks değil mutlak adrestir (`.org RESET_VECTOR`); CCS tarzı `.sect ".reset"` / `.sect ".int09"` de çalışır.
Reset vektörü: `.org RESET_VECTOR` + `.word start` (yazılmazsa `start`/`main` etiketi kullanılır).
`WDTCTL = WDTPW|WDTHOLD` yazmazsanız gerçek donanımdaki gibi ~32768 cycle sonra reset olur.

## Gerçek karta göre doğrulama (CCS + LaunchPad)
`tools/hwcheck/` simülatörü gerçek MSP430G2553 ile karşılaştırır (Code Composer Studio kurulu ve MSP-EXP430G2ET takılı olmalı):

```bash
python3 tools/hwcheck/hwcheck.py            # TI cl430 ile byte byte kodlama + kartta çalıştırıp RAM sonuçlarını karşılaştırır
python3 tools/hwcheck/hwcheck.py --save     # kart sonuçlarını tests/hw_golden.json'a kaydeder (unittest kartsız doğrular)
python3 tools/hwcheck/symcheck.py           # SYMBOLS tablosunu CCS msp430g2553.h ile karşılaştırır
```
9 test programı (ALU/bayrak tablosu, atlamalar, adresleme modları, cycle sayıları, reset değerleri, kesme gecikmeleri) kartla birebir aynı sonucu verir. Kartta ölçülüp düzeltilen davranışlar: geçersiz BCD'de DADD hanesi ve V bayrağı, PUSH'ta SP'nin önce azalması (PUSH SP / PUSH x(SP)), PUSH.B'nin yalnızca bir byte yazması, PUSH #N / @Rn+ = 5 cycle, EINT'ten sonraki komutun kesmeden önce çalışması, çevre birimi erişiminin komut sonunda olması, LPM'den uyanma +2 cycle, PxIES yazınca PxIFG kurulması, PUC değerleri (P2SEL=0xC0, DCOCTL=0x60, BCSCTL3=0x05).

**Not:** G2553'te P2.6/P2.7 reset'te XIN/XOUT'tur (P2SEL=0xC0); GPIO olarak kullanmak için gerçek kartta olduğu gibi `bic.b #BIT6|BIT7, &P2SEL` gerekir.

## Sınırlar
ADC10, Timer1_A, comparator, flash controller, SPI/I²C, capture ve PWM çıkış modları yok. BCS saat register'ları saklanır ama saati değiştirmez.
Kalibrasyon sabitleri `cpu.py` başında: `ACLK_DIV` (ACLK≈12 kHz), `UART_BITS`. Flash'a yazma yok sayılır (uyarı verir). Reset, RAM'deki `.org 0x0200` verisini geri yükler.
