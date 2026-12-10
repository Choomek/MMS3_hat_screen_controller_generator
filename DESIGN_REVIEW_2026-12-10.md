# MMS3 HAT – Screen Controller: przegląd projektu (design review)

**Projekt:** `Hardware/MMS3_hat_templates.kicad_pro` (KiCad 9, schemat hierarchiczny: 4 arkusze szablonu + 11 arkuszy User Area, PCB 4-warstwowe 100 × 50 mm)
**Commit:** `34e686c` „skonczony routing v1”
**Data:** 2026-12-10
**Narzędzie:** kicad-happy 3.0.2. Wyniki JSON są w `analysis/2026-12-10_1522/`.

| Analizator | Status |
|---|---|
| `analyze_schematic.py` | ✅ uruchomiony |
| `analyze_pcb.py --full --proximity --schematic` | ✅ uruchomiony |
| `cross_analysis.py` (schemat ↔ PCB) | ✅ uruchomiony |
| `analyze_emc.py` | ✅ uruchomiony (EMC risk score 31/100) |
| `analyze_thermal.py` | ⚠️ uruchomiony, ale pominął wszystkie elementy (brak danych o mocy / MPN) – szacunek ręczny niżej |
| SPICE | ❌ brak symulatora (ngspice / LTspice / Xyce nie są zainstalowane) |
| `analyze_gerbers.py` | ❌ katalog `Hardware/jlcpcb/gerber/` jest pusty |
| Lifecycle audit | ❌ nie wykonany (tylko 3/60 unikalnych części ma MPN, brak kluczy API) |
| Datasheety | ❌ brak katalogu `datasheets/`; weryfikacja pinów to wyłącznie spójność plików + wiedza inżynierska (patrz „Ograniczenia”) |
| Delta vs poprzedni przegląd | ✅ ręczne porównanie z `CHANGES.md` |

---

## Werdykt

**Płytka NIE jest gotowa do zamówienia.** Są 2 błędy krytyczne (zamienione MOSI/MISO w ChainBus SPI oraz niepodłączony pad GND na PCB) i kilka ostrzeżeń funkcjonalnych. Wszystkie da się poprawić bez większych zmian w layoucie.

## Znaleziska krytyczne i ostrzeżenia

| # | Waga | Problem | Podstawa | Sekcja |
|---|---|---|---|---|
| 1 | **CRITICAL** | ChainBus SPI: **MOSI i MISO są zamienione** na RP2350 (GPIO0 = SPI0 RX ma MISO, GPIO3 = SPI0 TX ma MOSI). Jako slave sprzętowy SPI0 nie zadziała. To regresja względem `CHANGES.md` §1.1 | raw PCB | [1](#1-chainbus-spi--zamiana-mosimiso) |
| 2 | **CRITICAL** | **Niepodłączony pad GND: U1601 pin 8 (VSSA, STM32F103)** leży na osobnej wyspie miedzi. Sieć GND = 2 wyspy (RT-001) | PCB connectivity graph | [2](#2-niepodłączony-vssa-u1601) |
| 3 | WARNING | **GPIO20 (`LED1`) wisi w powietrzu**: etykieta `LED1` jest tylko na U601.32, brak diody i rezystora | raw sch + PCB | [3](#3-diody-led-led1-i-literówka-hdp) |
| 4 | WARNING | **Literówka `MCU_COMP.HDP`** (zamiast `HPD`): R601 + D603 nie są podłączone do sygnału HPD | raw sch + PCB | [3](#3-diody-led-led1-i-literówka-hdp) |
| 5 | WARNING | **+5V ≈ 4,5 V**: sprzężenie zwrotne TPS54560 jest brane **przed** diodą OR D403 (SS510B). HDMI +5V jest poniżej minimum 4,8 V, a AMS1117 pracuje na granicy dropoutu | sch + obliczenia | [4](#4-zasilanie-5v) |
| 6 | WARNING | **HMI USB-C (J1401) jako źródło**: VBUS na stałe = +5V, bez load switcha i limitu prądu. Rp 22 kΩ ogłasza **1,5 A**. Kabel C-C do innego źródła (laptop) zwiera oba VBUS | sch | [5](#5-hmi-usb-c-j1401--host) |
| 7 | WARNING | Bilans mocy: 1,5 A ogłoszone na USB + ekran przekracza limit **185 mA/hat @12 V** (BRD_VIN) ze standardu ChainBus | sch + CHANGES.md | [5](#5-hmi-usb-c-j1401--host) |
| 8 | WARNING | TVS **D401 SMF58CA** (VBR 64,4–71,2 V, Vc 93,6 V) nie chroni TPS54560 (abs max VIN 65 V) | opis LCSC w sch + wiedza | [6](#6-przetwornica-tps54560-u401) |
| 9 | WARNING | RP2350 (U601): **tylko 4 przelotki** pod padem EP, który jest **jedyną masą** układu (analizator: min. 9) | PCB | [8](#8-pcb--layout) |
| 10 | WARNING | LED D601 + 1 kΩ **na linii SWCLK** RP2350: w spoczynku linia stoi na ok. 1,6 V (pull-up wewn. vs LED), czyli w obszarze nieokreślonym | sch, wnioskowanie | [7](#7-pozostałe-uwagi-do-schematu) |
| 11 | WARNING | Elementy za blisko krawędzi: D1502 0,28 mm, C403/C405/C407/C409 0,34 mm, D301 0,42 mm | PCB | [8](#8-pcb--layout) |
| 12 | WARNING | AMS1117 (U101) ma na wyjściu tylko 10 µF ceramiczny 0603 (C102). Klasyczny AMS1117 wymaga ESR > 0 (tantal 22 µF), inaczej może oscylować | wnioskowanie | [4](#4-zasilanie-5v) |
| 13 | WARNING | Duża pętla prądowa przetwornicy (SW-003, ok. 87 mm²) i brak przelotek GND przy TVS D401 (ES-002) | EMC | [9](#9-emc) |

---

## Delta vs poprzedni przegląd (`CHANGES.md`)

`CHANGES.md` opisuje starszą iterację (inne oznaczenia: U701, LMR38020). Porównanie otwartych punktów:

| Punkt z CHANGES.md | Status teraz |
|---|---|
| §1.1 SPI0 slave: GPIO0 = MOSI, GPIO3 = MISO | ❌ **REGRESJA**: znów GPIO0 = MISO, GPIO3 = MOSI |
| §1.2 PSRAM CS na GPIO8 (QMI CS1n) | ✅ zachowane (GPIO8 → R610 → U1201 CE, pull-up R604 10k) |
| §1.3 topologia TMDS: GPIO → R → (złącze + ESD) | ✅ zachowane (R612/R619–R625 220 Ω, TPD12S016 po stronie złącza) |
| §1.4 CT_HPD sterowany z GPIO | ✅ teraz GPIO10. **Dokumentacja nieaktualna** (mówi GPIO20) |
| HMI USB nie może być hostem | 🟡 częściowo: Rp 22k + VBUS = +5V, ale bez load switcha (pkt 6) |
| Symbol wtyku zamiast gniazda USB-C | ✅ footprint `TYPE-C-SMD_HX-TYPE-C-16PIN` (gniazdo) |
| Kondensatory kwarcu nieustalone | ✅ C601/C618 33 pF dla 12 MHz/20 pF: CL ≈ 16,5 + ~3 pF ≈ 19,5 pF |
| Okres TPL5010 nieustalony | ✅ R1101 = 1 kΩ (ok. 200 ms, wnioskowanie: tabela Rext w DS) |
| PWR_FLAG na VREG_AVDD / +1V1 | ❌ nadal brak (RS-001, tylko kosmetyka ERC) |
| Bilans mocy 185 mA/hat | ❌ nadal otwarte, gorzej przez Rp 1,5 A |
| ESD USB po stronie MCU, brak 1k w BOOTSEL | ✅ naprawione (D1403/D1504 przy złączu, R605 1k) |

**Mapa GPIO w CHANGES.md §4 nie odpowiada projektowi.** Zmieniło się HSTX (teraz 12/13 = CLK, 14/15 = D0, 16/17 = D1, 18/19 = D2), CT_HPD = GPIO10, USB natywne, a nie PIO. Firmware musi wziąć mapowanie ze schematu, nie z CHANGES.md.

---

## Szczegóły

### 1. ChainBus SPI: zamiana MOSI/MISO
Zweryfikowane na PCB (pady U601):

| Pin U601 | GPIO | Funkcja SPI0 (RP2350) | Sieć teraz | Powinno być (slave) |
|---|---|---|---|---|
| 2 | GPIO0 | SPI0 RX | `Chainbus.MISO` | **Chainbus.MOSI** |
| 3 | GPIO1 | SPI0 CSn | `Chainbus.CS` | ✅ |
| 4 | GPIO2 | SPI0 SCK | `Chainbus.SCK` | ✅ |
| 5 | GPIO3 | SPI0 TX | `Chainbus.MOSI` | **Chainbus.MISO** |

W układzie obecnym RP2350 może być tylko masterem SPI0, a standard ChainBus tego zabrania (`CHANGES.md` §1.1). PIO pozwoliłoby obejść problem programowo, ale kosztem maszyn stanowych, które HSTX/DVI i tak potrzebuje. **Poprawka:** zamienić etykiety na GPIO0 i GPIO3 w `MCU.kicad_sch` i przeprowadzić 2 ścieżki na PCB (są blisko siebie).

### 2. Niepodłączony VSSA (U1601)
`connectivity_graph['GND']`: 2 wyspy. Jedyny pad na drugiej wyspie to **U1601.8 (VSSA)**, przerwa w okolicy (159,9; 121,0) na F.Cu. Bez VSSA ADC i reset/PVD w STM32 nie mają poprawnej masy analogowej. Datasheet F103 wymaga połączenia VSSA z VSS.
**Poprawka:** dociągnąć ścieżkę lub przelotkę z pinu 8 do GND, ponownie wylać strefy (`B`) i uruchomić DRC (Unconnected items = 0).

### 3. Diody LED: `LED1` i literówka `HDP`
- `LED1` (GPIO20, U601.32) to sieć z jednym pinem na schemacie i na PCB. Brakuje LED i rezystora (pewnie miał być układ jak przy LED2: R614 1k + D605).
- `MCU_COMP.HDP` (`MCU.kicad_sch:9039`) zawiera tylko R601.1. D603 miała pokazywać HPD, a nie jest podłączona. **Poprawka:** zmienić etykietę na `MCU_COMP.HPD`.
- Analizator nie oznaczył `LED1` jako NT-001 (etykieta lokalna bez drugiego końca). Wyłapane ręcznie.

### 4. Zasilanie +5V
```
VIN_CHAINBUS (do 48 V, J201/J202 pin 9-15)
 ├─ D401 SMF58CA (TVS), C401 100µF/80V, stos 4+4×10µF/50V (Cap_protec, R401/R402 24k9 balans)
 └─ U401 TPS54560 (buck, fsw ≈ 767 kHz z RT=240k, EN pływa = włączony, UVLO domyślne)
      L401 10µH, D402 SS510B, Cout 5×22µF/25V
      FB: R405 43k / R406 8k2 → Vout = 0,8 × (1 + 43/8,2) = 4,995 V   ← mierzone PRZED diodą
      └─ D403 SS510B (OR) ─┐
J1501 VBUS ─ D1502 SS14 ───┼─► +5V (≈ 4,4–4,6 V) ── J201/J202 pin 3,5 (wspólna szyna +5V ChainBus!)
                           ├─ J1401 VBUS (HMI host, bez przełącznika)
                           ├─ U801 TPD12S016 → HDMI_SUPPLY (≈ 4,5 V)
                           ├─ J1701 pin 1 (ekran)
                           └─ U101 AMS1117-3.3 → +3V3 (C102 10µF ceram.)
                                 └─ U601 VREG (L601 3,3µH) → +1V1 (DVDD), RC 33Ω/4,7µF → VREG_AVDD
```
- **Spadek na D403:** SS510B ma Vf ≈ 0,45–0,5 V przy kilkuset mA (0,85 V przy 5 A według opisu LCSC). +5V ≈ 4,5 V. Specyfikacja HDMI wymaga 4,8–5,3 V na pinie 18. **Poprawka:** wziąć górę R405 z węzła za D403 (+5V) albo użyć idealnej diody / load switcha z kontrolą prądu wstecznego.
- **AMS1117:** headroom 4,5 − 3,3 = 1,2 V przy typowym dropoucie ok. 1,1 V. Przy wyższym prądzie (ekran z 3V3?) +3V3 może spaść. Do tego wymóg ESR na wyjściu (pkt 12). Warto rozważyć LDO o niskim dropoucie, stabilny z ceramiką (np. 500 mA – 1 A, dropout < 0,3 V).
- **Stos `Cap_protec` jest poprawny:** C402/C404/C406/C408 (VIN → środek) oraz C403/C405/C407/C409 (środek → GND) są symetryczne. Każdy kondensator widzi VIN/2 (24 V przy 48 V), efektywnie ok. 15 µF nominalnie (mniej po DC-bias). Wada: większa indukcyjność pętli wejściowej (patrz EMC).
- **Szyna +5V jest wspólna z ChainBus** (J201/J202 piny 3 i 5). Hat wystawia swoją przetwornicę na wspólną szynę (przez D403) i zasila z niej host USB. Sprawdź, czy standard ChainBus na to pozwala (kilka hatów + backplane na jednej szynie 5V).

### 5. HMI USB-C (J1401): host
- CC1/CC2: R1408/R1409 22 kΩ do +5V (przez R1401 0 Ω), czyli **Rp = 1,5 A @ 5 V**. Analizator zgłosił UC-003 „brak 5,1k” i jest to **fałszywy alarm**, bo port jest źródłem.
- D+/D−: R1402/R1405 22 kΩ do GND. Spełnia wymaganie hosta USB 2.0 (14,25–24,8 kΩ). Seria 33 Ω (R615/R616) do RP2350, ESD D1403 przy złączu ✅.
- **Problem:** VBUS jest podłączone na stałe. Źródło Type-C musi trzymać vSafe0V, dopóki nie wykryje Rd. Bez tego kabel C-C do laptopa lub ładowarki zwiera dwa źródła 5V, a zwarcie po stronie urządzenia nie ma żadnego limitu prądu. **Poprawka:** load switch z ograniczeniem prądu (np. TPS2553/AP2553 ustawiony na 0,5–1 A) sterowany z GPIO lub z detekcji CC. Do tego Rp 56 kΩ (Default USB), żeby zmieścić się w budżecie.
- **Budżet:** 185 mA @ 12 V ≈ 2,2 W na hat. Samo ogłoszenie 1,5 A × 5 V = 7,5 W przekracza ten limit wielokrotnie.

### 6. Przetwornica TPS54560 (U401)
- Vout 4,995 V ✅, fsw ≈ 767 kHz (wzór z DS: RT[kΩ] = 311890 / fsw^1,0793).
- Przy 48 V: D ≈ 0,104, czyli t_on ≈ 136 ns. To blisko minimalnego czasu włączenia TPS54560 (ok. 135 ns typ., wnioskowanie). Przy wyższym VIN możliwe pomijanie impulsów. Rozważ RT ok. 400–500 kHz (np. RT ≈ 470k), co da też mniejsze straty przełączania.
- EN niepodłączone: dozwolone (wewnętrzne źródło prądowe), ale bez UVLO. Opcjonalnie dodać dzielnik UVLO.
- **TVS D401 SMF58CA:** VRWM 58 V, VBR 64,4–71,2 V, Vc 93,6 V. Napięcie przebicia jest już na granicy abs max TPS54560 (65 V), więc przy przepięciu układ dostaje więcej niż 65 V. Dla wejścia 48 V z układem 60/65 V nie ma dobrego TVS. Albo obniżyć wymóg VIN, albo dać przetwornicę 80–100 V (np. LM5164/LMR38020 100 V, jak w CHANGES.md), albo TVS z VBR < 60 V przy wejściu ≤ 42 V.
- L401 YSPI1050-100M 10 µH: tętnienie przy 48 V ok. 0,58 A p-p, OK. Isat do sprawdzenia w DS (brak pliku).
- Kompensacja (R403 12k / C410 4,7n / C411 47p): nie weryfikowana (brak DS i SPICE).

### 7. Pozostałe uwagi do schematu
- **SWCLK + LED (R607/D601):** RP2350 ma wewnętrzny pull-up na SWCLK. LED do GND przez 1k ustala w spoczynku ok. 1,5–1,7 V. To działa, gdy debugger steruje linią, ale bez debuggera wejście pływa w strefie przejściowej (pobór prądu, szum). Lepiej przenieść LED na wolny GPIO albo bufor.
- **TPL5010 (U1102):** RSTn → R1102 0 Ω → RUN, równolegle S602 i R1608 (nRST ST-Link). Według CHANGES.md RSTn jest open-drain, więc nie ma konfliktu. *Do potwierdzenia w DS*: jeśli wyjście jest push-pull, przycisk i debugger zwierają wyjście. Okres ok. 200 ms przy Rext = 1k jest bardzo krótki dla watchdoga zewnętrznego. Upewnij się, że to zamierzone.
- **ST-Link (U1601):** schemat zgodny z klasycznym ST-Link V2: PA5/PB13 → SWCLK 22 Ω, PB14 (+PB12 100 Ω) → SWDIO, PB0 → nRST, PA0 = 3V3/2 (pomiar T_VCC), PC13/PC14 pull-down, Q1601 MMST3904 + 1,5k jako przełączany pull-up D+ (USB_RENUM/PA15), LED dwukolorowy na PA9. UART: PA2 (USART2_TX) → GPIO25 (UART1 RX), PA3 (RX) ← GPIO24 (UART1 TX), skrzyżowanie poprawne ✅.
- **RP2350:** VREG_AVDD RC 33 Ω/4,7 µF ✅, +1V1 4,7 µF + 4×100 nF ✅, kwarc z seryjnym 1k na XOUT ✅, QSPI_SS pull-up 10k + BOOTSEL (R605 1k + S601) ✅, I2C0 (GPIO4/5), I2C1 DDC (GPIO6/7), UART1 (24/25), SPI1 touch (26–29: SCK/TX/RX/CSn) – funkcje zgodne z tabelą GPIO (wnioskowanie, bez DS na dysku).
- **L601:** RP2350 HW Design Guide wymaga określonej orientacji cewki (kropka / biegun). Sprawdź orientację footprintu C42411119 na PCB.
- **TPD12S016:** LS_OE stale na 3V3 przez R803 ✅, CT_HPD z GPIO10 ✅, CEC_A tylko na TP803 (CEC nieużywane – OK).
- **U302 / SEL1:** OE# podciągnięty R310 10k, LED D301 sygnalizuje wybór ✅. Szablon nie był modyfikowany zgodnie z README.
- **Arkusze osierocone:** `dcdc.kicad_sch`, `Power_Connector.kicad_sch`, `SWD.kicad_sch` nie są w hierarchii (stare kopie, np. D401 = M7 w Power_Connector). Można je usunąć z repo, żeby nie myliły.

### 8. PCB / layout
- **Płytka:** 100 × 50 mm, 4 warstwy (F/In1/In2/B), 1,6 mm, soldermaska czarna, stackup zgodny z JLC 7628 (prepreg 0,2104 mm). 193 footprinty (170 TOP / 23 BOT), 404 przelotki, 1608 segmentów.
- **Routing:** 1 niekompletna sieć: GND (pkt 2).
- **Synchronizacja schemat ↔ PCB:** zgodna. Wszystkie oznaczenia, wartości i footprinty się zgadzają. Różnice to tylko grafiki (`#SYM101/102` na schemacie, logo `G***` na PCB). Sieci na padach U601, U1001, U1201, U501, U1601 sprawdzone ręcznie ✅.
- **Pary różnicowe:** (sumy obu odcinków przez rezystory serii)

  | Para | + [mm] | − [mm] | Δ | Ocena |
  |---|---|---|---|---|
  | TMDS CLK | 17,50 | 18,19 | 0,69 | OK (DVI 252 Mb/s, tolerancja ok. 2 mm) |
  | TMDS D0 | 16,50 | 16,32 | 0,18 | OK |
  | TMDS D1 | 15,89 | 16,01 | 0,12 | OK |
  | TMDS D2 | 16,28 | 15,90 | 0,38 | OK |
  | HMI USB | 33,46 | 33,91 | 0,45 | OK (USB FS) |
  | BOOT USB | 11,89 | 11,90 | 0,01 | OK |

- **Impedancja (sugestia):** TMDS na F.Cu ma szerokość 0,15 mm nad In1 (0,21 mm FR4). Daje to ok. 78 Ω single-ended (szacunek), więc różnicowo raczej powyżej 100 Ω. Przy 15 mm i 252 Mb/s nie jest to krytyczne. Dla zapasu ustaw parę ok. 100 Ω w kalkulatorze JLC.
- **Przelotki termiczne:** U401 15 ✅, **U601 tylko 4** (EP = jedyna masa RP2350; Pico 2 ma ich więcej). Dodaj do 9 lub więcej.
- **Odległość od krawędzi:** D1502 0,28 mm, C403/C405/C407/C409 0,34 mm, D301 0,42 mm. Złącza USB/HDMI/J1701 wystają poza krawędź celowo (montaż krawędziowy, fałszywy alarm). Przy panelizacji V-cut odsuń elementy na ≥ 0,5 mm.
- **DFM:** min. ścieżka 0,15 mm, min. odstęp **0,12 mm** (< 0,127 mm standard JLC), pierścień przelotki **0,1 mm** (< 0,125 mm standard). To wymaga tieru „advanced” według tabeli kicad-happy (dane JLC z 01.2025, sprawdź aktualne możliwości dla 4L). Lepiej poszerzyć do standardu.
- **Via-in-pad (VP-001, 29×):** przelotki w padach C602/C608/C609/C610/C613/C1605, R1402/R1405, D1403.3, U801.6 i we wszystkich TP. W padach elementów SMD (0402) grozi to odsysaniem cyny i tombstoningiem. Przy JLC albo filled/capped via-in-pad, albo przesunąć przelotki obok padów. W TP nie ma problemu.
- **Fiducjale:** brak (FD-001). JLC dodaje je na ramce panelu, ale przy QFN-60 0,4 mm i własnym montażu dodaj 3 na TOP.
- **Silk na padzie:** C405 (SK-001).
- **Punkty testowe:** 19 TP. Na szynach +5V/+3V3/+1V1/GND brakuje dedykowanych TP (VIN, FB, COMP, RT są ✅).

### 9. EMC
- **SW-003:** pętla gorąca U401 ok. 87 mm² (cel < 25 mm²). Analizator mierzy przez C401. W praktyce HF prowadzi stos `Cap_protec`, który wydłuża pętlę (2 kondensatory w szereg). Umieść 100 nF/100 V bezpośrednio VIN–GND przy pinach U401 (rozwiązanie „CHF” z CHANGES.md).
- **ES-002 / ES-001:** TVS D401 bez przelotki GND w promieniu 3 mm i daleko od J202. U801 ma 1 przelotkę GND, dodaj drugą.
- **RP-001 (12 error / 9 warning):** analizator żąda przelotek GND przy zmianach warstw. Przy płaszczyznach GND na obu warstwach wewnętrznych i 227 przelotkach zszywających to w większości **przesada**. Dla USB D± (HMI 2 przelotki, BOOT 2) i SCLK QSPI warto mieć przelotkę GND ≤ 1 mm od przejścia.
- **GP-001:** sieci `CLK`/`DIO` programatora STM32 mają 75–88% pokrycia płaszczyzną odniesienia, czyli przechodzą nad wycięciem w strefie. Niska szybkość, niskie ryzyko.
- **CK-003:** zegary (HSTX CLK, XIN/XOUT, SWCLK) przy złączu J601. Akceptowalne dla nagłówka debug.
- **SW-001:** harmoniczne 767 kHz w paśmie 30–88 MHz. Typowe, zależy od pętli gorącej.

### 10. Termika (szacunek ręczny, nie z analizatora)
| Element | P strat | Ocena |
|---|---|---|
| U101 AMS1117 (SOT-223) | (4,5 − 3,3) × ~0,2 A ≈ 0,25 W, ΔT ≈ +20 °C | OK |
| U401 TPS54560 (HSOP-8, 15 przelotek) | ~0,3–0,5 W przy 0,5 A wyj. | OK |
| D403 SS510B | ~0,45 V × 0,5 A ≈ 0,2 W | OK |
Przy pełnym 1,5 A na USB: D403 ok. 0,8 W, przetwornica ok. 1,2 W strat (a budżet mocy i tak jest przekroczony).

---

## Fałszywe alarmy / decyzje recenzenta

| Znalezisko | Decyzja |
|---|---|
| NT-001 ×13: pojedyncze sieci QSPI (U1001/U1201), STLINK RX/TX, Chainbus.SDA | **Fałszywe**: analizator nie scala magistral (bus alias). Na PCB wszystkie są podłączone do U601 |
| Sieci `SWD.*` oddzielone od `PROG_SWD.*` na schemacie | **Fałszywe**: na PCB jedna sieć (U601 + J601 + R1602/R1603/R1608/R1609) |
| UC-003 brak 5,1k na CC J1401 | **Fałszywe**: port źródła (Rp 22k). Prawdziwy problem opisany w pkt 6 |
| UC-001/UC-002 VBUS J1501 bez kondensatora/TVS | VBUS idzie przez D1502 do +5V (C420 100 µF, C101). Brak TVS na VBUS = sugestia |
| PU-001 SDA/SCL U501 | **Fałszywe**: R308/R304 10k do 3V3 |
| PU-001 TPL5010 DELAY/RSTn | **Fałszywe**: DELAY = Rext do GND, RSTn ma R606 10k na RUN |
| RS-001 +1V1, VREG_AVDD bez źródła | **Fałszywe**: wewnętrzny regulator RP2350 i filtr RC. Dodaj PWR_FLAG dla czystego ERC |
| SS-001 MPN < 50% | **Złagodzone**: wszystkie części montowane (bez TP i otworów) mają numer LCSC poza 7: J1601, J1701, J601, U401, U1201, D1502, U1001 |
| PM-002 nawis J1401/J1501/USB901/J1701 | **Celowe**: złącza krawędziowe |
| EG-001 USB901 13 pinów bez ESD | **Fałszywe**: TMDS/DDC/HPD/CEC idą bezpośrednio na TPD12S016 |

## Ograniczenia przeglądu (nie wykonano)

- **Datasheety:** brak `datasheets/` i kluczy API dystrybutorów. Wszystkie oceny pinoutów i parametrów (TPS54560 t_on, SMF58CA, AMS1117 ESR, TPL5010 RSTn/Rext, funkcje GPIO RP2350) to **wnioskowanie**, nie weryfikacja z DS. Priorytet do sprawdzenia w DS: RP2350A (pinout QFN-60, funkcje GPIO), TPD12S016, TPL5010, TPD2EUSB30, footprint L601.
- **SPICE:** nie wykonano (brak ngspice). Kompensacja TPS54560 i filtr RC VREG_AVDD nie były symulowane.
- **Termika:** analizator pominął elementy (brak MPN/danych mocy), w raporcie jest szacunek ręczny.
- **Gerbery:** brak plików produkcyjnych (`jlcpcb/gerber/` pusty).
- **Lifecycle:** nie wykonano (brak MPN).
- **ERC/DRC KiCad:** `kicad-cli` niedostępny w tym środowisku. Uruchom ERC i DRC w KiCadzie po poprawkach.
- **Wypełnienie stref:** analiza zakłada, że strefy w `.kicad_pcb` są aktualnie wylane. Przed DRC wylej je ponownie (`B`).

## Lista poprawek (kolejność)

1. Zamienić Chainbus MOSI/MISO na GPIO0/GPIO3 (schemat + PCB).
2. Podłączyć U1601.8 VSSA do GND, wylać strefy, DRC = 0 unconnected.
3. Etykieta `MCU_COMP.HDP` → `MCU_COMP.HPD`. Dodać LED + R na `LED1` (GPIO20) albo usunąć etykietę.
4. Przenieść FB TPS54560 za D403 (albo idealna dioda), żeby +5V ≈ 5,0 V.
5. HMI USB: load switch z limitem prądu na VBUS + Rp 56k. Przeliczyć budżet mocy hat (185 mA @ 12 V).
6. Przemyśleć ochronę VIN (TVS vs abs max 65 V) albo przetwornicę 100 V. Rozważyć fsw ok. 400–500 kHz.
7. AMS1117 → LDO o niskim dropoucie stabilny z ceramiką (albo tantal 22 µF na wyjściu).
8. Dodać przelotki pod EP RP2350 (≥ 9), 100 nF HF przy VIN/GND U401, przelotki GND przy D401/U801.
9. Odsunąć D1502, C403–C409, D301 od krawędzi. Usunąć via-in-pad z padów 0402. Poszerzyć odstępy do ≥ 0,127 mm i pierścienie do ≥ 0,125 mm (standard JLC).
10. LED SWCLK przenieść na GPIO. Dodać fiducjale. Usunąć osierocone arkusze. Zaktualizować `CHANGES.md` / mapę GPIO.

## Mocne strony projektu
1. Poprawna topologia TMDS (seria 220 Ω → złącze + TPD12S016) z dobrym dopasowaniem długości (Δ ≤ 0,7 mm).
2. Zasilanie RP2350 zgodne z HW Design Guide: VREG z 3,3 µH, RC na VREG_AVDD, pełne odsprzęganie DVDD/IOVDD.
3. Poprawne obciążenie kwarców (12 MHz i 8 MHz / 20 pF → 33 pF), seryjne 1k na XOUT.
4. PSRAM na QMI CS1n (GPIO8) z pull-upem, BOOTSEL z rezystorem 1k.
5. Stos kondensatorów wejściowych z rezystorami balansującymi jako zabezpieczenie przed zwarciem pękniętego MLCC.
6. Schemat i PCB w pełni zsynchronizowane, przelotki termiczne U401 adekwatne, dużo punktów testowych w obszarze przetwornicy.
