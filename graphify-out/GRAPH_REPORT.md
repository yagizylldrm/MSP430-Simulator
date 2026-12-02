# Graph Report - msp430sim  (2026-12-02)

## Corpus Check
- 23 files · ~25,298 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 9 file(s) not represented in the graph (top: .asm 7, (none) 1, .ccxml 1)

## Summary
- 405 nodes · 823 edges · 18 communities (9 shown, 9 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 47 edges (avg confidence: 0.86)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `bb8b385c`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- App
- cpu.py
- asm.py
- test_sim.py
- MSP430
- TimerA
- cli.py
- ccs.py
- Gui
- Board3D
- run
- MSP430 Simulator (G2553) — kart gerektirmez
- run.sh script
- msp430sim
- cases.py

## God Nodes (most connected - your core abstractions)
1. `App` - 57 edges
2. `MSP430` - 44 edges
3. `assemble()` - 34 edges
4. `Board3D` - 27 edges
5. `Asm` - 18 edges
6. `run()` - 18 edges
7. `TimerA` - 15 edges
8. `run_cli()` - 14 edges
9. `UART` - 12 edges
10. `words()` - 12 edges

## Surprising Connections (you probably didn't know these)
- `Examples` --uses--> `MSP430`  [INFERRED]
  tests/test_sim.py → msp430sim/cpu.py
- `Peripherals` --uses--> `MSP430`  [INFERRED]
  tests/test_sim.py → msp430sim/cpu.py
- `Programs` --uses--> `MSP430`  [INFERRED]
  tests/test_sim.py → msp430sim/cpu.py
- `RealBoard` --uses--> `MSP430`  [INFERRED]
  tests/test_sim.py → msp430sim/cpu.py
- `Gui` --uses--> `App`  [INFERRED]
  tests/test_sim.py → msp430sim/gui.py

## Import Cycles
- None detected.

## Communities (18 total, 9 thin omitted)

### Community 1 - "cpu.py"
Cohesion: 0.06
Nodes (5): Periph, Plain, Port, UART, WDT

### Community 2 - "asm.py"
Cohesion: 0.14
Nodes (6): Asm, AsmError, _reg(), Result, _split(), _strip_comment()

### Community 3 - "test_sim.py"
Cohesion: 0.10
Nodes (7): assemble(), AsmRobustness, Encoding, Examples, Peripherals, RealBoard, words()

### Community 6 - "cli.py"
Cohesion: 0.13
Nodes (6): find_tk_python(), run_cli(), main(), entry_point(), main(), CommandLine

### Community 7 - "ccs.py"
Cohesion: 0.13
Nodes (13): ccs_root(), _cgt(), dss_run(), flat(), map_symbol(), parse_ti_txt(), ti_build(), main() (+5 more)

### Community 9 - "Board3D"
Cohesion: 0.07
Nodes (12): _anchor(), Board3D, upd(), upd(), dip_xy(), draw(), _hull(), mix() (+4 more)

### Community 10 - "run"
Cohesion: 0.11
Nodes (9): Alu, build(), Cycles, Programs, PullUp, Reference, run(), Symbols (+1 more)

### Community 12 - "MSP430 Simulator (G2553) — kart gerektirmez"
Cohesion: 0.25
Nodes (7): Diğer Kullanım Seçenekleri, Gerçek karta göre doğrulama (CCS + LaunchPad), Hızlı Başlangıç, MSP430 Simulator (G2553) — kart gerektirmez, Neler var, Sözdizimi, Sınırlar

### Community 15 - "cases.py"
Cohesion: 0.16
Nodes (10): all_programs(), alu_cases(), alu_programs(), cycles_program(), _flagname(), irq_program(), jumps_program(), modes_program() (+2 more)

## Knowledge Gaps
- **1 isolated node(s):** `msp430sim`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 117 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **9 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `App` connect `App` to `MSP430`, `cli.py`, `Gui`, `Board3D`, `run`?**
  _High betweenness centrality (0.254) - this node is a cross-community bridge._
- **Are the 3 inferred relationships involving `App` (e.g. with `Board3D` and `MSP430`) actually correct?**
  _`App` has 3 INFERRED edges - model-reasoned connections that need verification._
- **What connects `msp430sim` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `App` be split into smaller, more focused modules?**
  _Cohesion score 0.07364114552893045 - nodes in this community are weakly interconnected._
- **Why does `MSP430` connect `MSP430` to `App`, `cpu.py`, `test_sim.py`, `cli.py`, `ccs.py`, `run`?**
  _High betweenness centrality (0.190) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `MSP430` (e.g. with `App` and `Examples`) actually correct?**
  _`MSP430` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `cpu.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06423034330011074 - nodes in this community are weakly interconnected._