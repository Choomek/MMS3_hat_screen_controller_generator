# Design review — HAT `MMS3_hat_screen_controller_generator` (karta graficzna RP2350 + HDMI)

| | |
|---|---|
| **Data** | 2026-12-11 |
| **Projekt** | `MMS3_hat_screen_controller_generator/Hardware/MMS3_hat_templates.kicad_sch / .kicad_pcb / .kicad_pro / .kicad_dru` |
| **Stan repo** | HEAD `3ec5dfd` „delikatne poprawki + claude review” (2026-12-10 18:17) |
| **Wzorzec** | MMS3 (komputer główny, projekt działający): `MMS3/MMS3/MMS3.*` |
| **Narzędzia** | kicad-happy 3.0.2 (schematic, pcb `--full --proximity --schematic`, cross_analysis, EMC, thermal), KiCad CLI 10.0.8 (DRC/ERC na kopiach plików), własne pomiary geometrii z surowego `.kicad_pcb`, datasheety z `datasheets/` |
| **Zasada** | **W projekcie niczego nie zmieniano.** Wszystkie wyniki, kopie robocze i obrazy są w `review_2026-12-11/` (poza oboma repozytoriami). `git status` hata po analizie: tylko wcześniej istniejący, nieśledzony katalog `datasheets/`. |

> ⚠️ W trakcie analizy KiCad miał otwarty projekt hata (pliki `.lck`). Przegląd dotyczy stanu **zapisanego na dysku**. Niezapisane zmiany z edytora nie są uwzględnione.

---

## 1. Werdykt

**HAT NIE JEST GOTOWY DO ZAMÓWIENIA.** Są 4 problemy krytyczne:

- **K1 i K2** sprawiają, że zmontowanej płytki **nie da się zaprogramować ani debugować** przez wbudowany programator.
- **K3** to niezgodność z wymaganiami layoutu regulatora rdzenia RP2350, które datasheet stawia jako obowiązkowe.
- **K4** to naruszenie strefy mechanicznej z szablonu.

Do tego dochodzi kilkanaście ostrzeżeń, z czego najważniejsze dotyczy architektury zasilania +5V.

Mocne strony projektu:

- Płytka jest w pełni zroutowana. DRC (KiCad 10.0.8) daje 0 błędów, 0 niepołączonych elementów i pełną zgodność schemat↔PCB.
- Większość uwag z przeglądu 2026-12-10 jest **poprawnie naprawiona**: SPI MISO/MOSI, VSSA, LED1, literówka HPD, przelotki w EP, LED na SWCLK.
- Pinouty RP2350, STM32F103, TPD12S016, APS6404L i W25Q128 zgadzają się z datasheetami (z wyjątkiem USB ST-Linka, patrz K1).
- Sekcja przetwornicy TPS54560B to wierna kopia działającego bloku z MMS3. Zgadzają się wartości elementów i nawet geometria rozmieszczenia (odległości identyczne co do 0,01 mm).
- Obie warstwy wewnętrzne to ciągła masa, co dla sygnałów jest lepsze niż w MMS3.

Szacowany nakład pracy na usunięcie problemów krytycznych:

| ID | Nakład | Co trzeba zrobić |
|---|---|---|
| K1 | ok. 15 min | zamiana dwóch etykiet + skrzyżowanie dwóch ścieżek po 1,6 mm |
| K2 | ok. 5 min | R1102 jako DNP albo zworka |
| K3 | 1–3 h | przeplanowanie okolicy U601/L601 według Pico 2 |
| K4 | 1–2 h | przesunięcie bloku C402–C409/U401/D402 |

---

## 2. Ustalenia krytyczne (blokujące)

### K1 — USB programatora ST-Link: zamienione D+ i D−

**Co jest nie tak**

| Pin U1601 | Funkcja wg DS | Sieć w projekcie | Dokąd prowadzi |
|---|---|---|---|
| 32 (PA11) | **USBDM** | `BOOT_D+` | R1619 33 Ω → `BOOT.D+` → J1501 A6/B6 (**D+**) oraz pull-up R1614 1,5 kΩ |
| 33 (PA12) | **USBDP** | `BOOT_D−` | R1618 33 Ω → `BOOT.D−` → J1501 A7/B7 (**D−**) |

**Skutek:** host wykryje urządzenie full-speed (pull-up siedzi na linii D+ złącza), ale STM32 nadaje odwróconą parę różnicową. Enumeracja się nie uda, więc wbudowany ST-Link jest bezużyteczny. STM32F103 nie ma programowej zamiany D+/D−.

**Podstawa**

- STM32F103xB DS, Table 5 „Medium-density STM32F103xx pin definitions” (s. 28, PDF s. 31): w LQFP48 pin 32 to PA11/USBDM, a pin 33 to PA12/USBDP.
- STM32F103 DS, uwaga 2 pod tabelą USB DC (PDF s. 73): „USBDP (D+) pin must be pulled up with a 1.5 kΩ resistor”.
- Datasheet złącza HX TYPE-C 16P (tabela pinów): A6 = DP1, A7 = DN1, B6 = DP2, B7 = DN2.
- **MMS3 robi to poprawnie:** U700 pin 33 (PA12) → R712 1,5 kΩ + R903 → D+ huba CH334P.

**Naprawa**

- W `programmer.kicad_sch` zamienić etykiety `BOOT_D+` i `BOOT_D−` na pinach 32/33 U1601.
- W PCB obie ścieżki U1601↔R1618/R1619 mają po ok. 1,6 mm (F.Cu), więc wystarczy je skrzyżować jedną przelotką.

**Weryfikacja:** Datasheet-verified (STM32 DS i HX DS) + Raw-file verified (pad_nets w `.kicad_pcb`).

### K2 — Watchdog TPL5010 (U1102) resetuje RP2350, gdy firmware nie podaje DONE

**Co jest nie tak**

- RSTn układu U1102 idzie przez R1102 0 Ω na RUN RP2350.
- R1101 = 1 kΩ, więc tIP = 200 ms (DS SNAS651A, Table 2).
- Szerokość impulsu resetu tRSTn = 320 ms.
- DS §8.3.3: jeśli DONE nie przyjdzie co najmniej 20 ms przed kolejnym zboczem WAKE, układ wystawia RSTn.

**Skutek:** wszędzie tam, gdzie nikt nie toggluje WAKE_DONE (GPIO23), RP2350 jest resetowany mniej więcej co 0,5 s:

- pusty flash przy pierwszym uruchomieniu;
- tryb BOOTSEL (bootrom USB);
- zatrzymanie rdzenia przez debugger SWD (breakpoint, halt podczas wgrywania);
- firmware, który nie obsługuje watchdoga.

Zmontowanej płytki praktycznie nie da się zaprogramować ani debugować. Razem z K1 hat nie ma w tej chwili żadnej pewnej ścieżki programowania.

RSTn jest open-drain, więc nie ma konfliktu elektrycznego z S602 i ST-Linkiem. Problem jest wyłącznie funkcjonalny.

**Naprawa (wybrać jedną)**

- R1102 domyślnie DNP, a watchdog aktywowany dopiero w wersji produkcyjnej.
- Zworka lub jumper na linii RSTn.
- Znacznie dłuższy tIP (R_EXT według Table 2/3) i obsługa DONE w pierwszych milisekundach boot2/aplikacji. To jednak nie rozwiązuje problemu BOOTSEL ani haltu SWD.

**Weryfikacja:** Datasheet-verified (TPL5010) + Raw-file verified.

### K3 — Layout regulatora rdzenia RP2350 (VREG) wyraźnie odbiega od wymagań datasheetu

RP2350 DS §6.3.8 (s. 452–455) mówi: *„Designers should follow the above schematic Figure 22 and layout Figure 23 as closely as possible”*. Stawia też twarde wymagania (cytaty z §6.3.8.1–2):

- *„It is critical keep the loop area of these current paths as small … as possible”*;
- *„For a multi-layer board (4 or more layers) please cut away any copper immediately underneath L_X / VREG_LX node”* (Fig. 24, warstwa 2);
- *„C_OUT must be 4.7 µF … maximum inductance of 6 nH”*;
- C_IN i C_OUT *„as close to the pins as practically possible”*;
- *„Avoid doing anything that might couple noise into VREG_AVDD”*.

Pomiary na podstawie surowego `.kicad_pcb` (wycinek: `img/crop_u601_top.png`):

| Element | Hat | Wymaganie (Pico 2, Fig. 23) | Ocena |
|---|---|---|---|
| Odległość L601 (pad LX) od pinu 48 VREG_LX | **5,8 mm**; ścieżka LX ok. **7,2 mm × 0,2 mm** (F.Cu) | L_X przyklejony do pinów, ścieżka LX ok. 1–2 mm | ❌ |
| C_OUT (C605, jedyny 4,7 µF na +1V1) | **ok. 15 mm od L601, ok. 11 mm od pinu 50**, po przeciwnej stronie U601 | C_OUT obok L_X, ≤ 6 nH | ❌ Sama ścieżka 0,2 mm × 11–15 mm to ok. 8–15 nH (Inference) |
| C_IN (C616, 4,7 µF) od VREG_VIN (pin 49) | ok. 6 mm | „as close as practically possible” | ⚠️ |
| Miedź pod L601 / LX na In1 | **ciągła GND na In1** pod L601 (F.Cu jest wycięta) | wycięcie na warstwie 2 (Fig. 24) | ❌ |
| Filtr VREG_AVDD (R609 / C617) | C617 ok. 3 mm od L601, w obszarze przejścia ścieżki LX | AVDD z dala od LX | ⚠️ |
| PGND (pin 47) do GND | najbliższa przelotka GND 1,15 mm | krótka ścieżka, 2 przelotki | ⚠️ / OK |
| Polaryzacja L601 (AOTA-B201610S3R3-101) | **nie zweryfikowano** | znacznik „+” od strony VREG_LX (Fig. 23/25) | ❓ sprawdzić ręcznie |
| Drugi 4,7 µF przy DVDD pin 23 | brak (C604 to 100 nF) | zalecany | sugestia |

**Skutek:**

- zaszumione lub niestabilne DVDD 1,1 V;
- większa emisja przy ~1–3 MHz i ich harmonicznych;
- ryzyko zawieszeń i resetów przy większym obciążeniu (HSTX/DVI, overclock 252–372 MHz pod DVI).

Na stole płytka może „ruszyć”, ale jest poza specyfikacją producenta.

**Naprawa:** odtworzyć układ z Fig. 23 (Pico 2 lub RP2350 Minimal Design Example, KiCad):

- L601, C616 i C605 tuż przy pinach 46–50;
- wycięcie In1 pod L601 i ścieżką LX;
- osobna przelotka GND dla C_IN;
- dodatkowy 4,7 µF przy pinie 23;
- filtr AVDD po drugiej stronie, z dala od LX.

**Weryfikacja:** Datasheet-verified (RP2350 DS §6.3.8) + Raw-file verified (pomiary geometrii).

### K4 — Elementy w mechanicznej strefie zakazanej szablonu (warunkowo krytyczne)

Szablon hata ma na warstwie Eco1.User rysunek „Front and Back keepout zone for DIN rail mount”:

- obrys: (80,90) (180.1,90) (180.1,98) (177.1,98) (172.1,93) (88.1,93) (83.1,98) (83.1,131.2) (87,135.1) (87,140) (80,140);
- osobny prostokąt „Mounting”: (173,133)–(180,140).

To pas wzdłuż górnej i lewej krawędzi. Poza elementami samego szablonu (H101–H104, J201/J202) w strefę wchodzą:

- **C403, C405, C407, C409** (dolna połowa dzielnika pojemności wejściowej, całe obudowy przy x ≈ 82 mm);
- **U401** (pady 1–4);
- **D402**, **R401**, **R402**, **R404** (częściowo).

Strefa jest narysowana na warstwie użytkownika, a nie jako rule area, więc **DRC jej nie widzi**. To dlatego nie pojawił się żaden błąd.

**Skutek:** możliwa kolizja z zatrzaskiem lub prowadnicą szyny DIN, co oznacza niezgodność ze standardem hata (README: obrys i mocowania są stałe).

**Naprawa:**

- przesunąć blok C402–C409, U401 i D402 w prawo (x ≥ 83,1 mm), albo
- potwierdzić z autorem szablonu, że strefa dotyczy tylko elementów wysokich lub THT.

Warto też zamienić rysunek z Eco1.User na prawdziwą *rule area* (keepout dla footprintów), żeby DRC to egzekwował.

**Weryfikacja:** Raw-file verified (Eco1.User + pozycje padów). Interpretacja strefy to Inference.

---

## 3. Ostrzeżenia

### W1 — +5V hata jest zarazem szyną +5V ChainBus (WYSOKI priorytet)

Sieć `+5V` hata jest połączona z pinami 3/5 J201/J202, czyli z **systemowym 5V całego stosu**. Zasilają ją trzy źródła przez diody OR:

| Źródło | Ścieżka | Napięcie na +5V |
|---|---|---|
| przetwornica MMS3 | D4 SS510B | ≈ 4,5 V |
| przetwornica hata U401 | D403 SS510B (FB mierzony przed diodą, 4,995 V − Vf) | ≈ 4,45–4,55 V |
| USB programatora J1501 | D1502 SS14 | ≈ 4,6–4,7 V przy małym prądzie |

Konsekwencje:

1. **Po podłączeniu PC do J1501** USB ma najwyższe napięcie, więc **port USB komputera staje się głównym źródłem 5V dla całego systemu** (MMS3 i wszystkie hat-y). Port ma 500/900 mA, więc spodziewać się wyłączenia portu lub brown-outów.
   - Gdy system jest wyłączony, PC zasila całą szynę 5V przez SS14.
   - MMS3 ma ten sam wzorzec na własnym USB, ale tutaj każdy hat dokłada kolejny taki port.
2. **Przetwornica hata zasila inne hat-y i MMS3**, a podział obciążenia między źródłami nie jest kontrolowany (różnice Vf diod i spadki na złączu).
3. **Budżet mocy według README:** 5V to 125 mA na hat, BRD_VIN to 185 mA na hat. Obciążenia hata na +5V:
   - AMS1117 → 3V3: ok. 120–180 mA (Inference);
   - ekran przez J1401 VBUS: typowo 300–900 mA dla 5–7" HDMI + USB touch;
   - TPD12S016 5V_OUT: ≤ 55 mA (DS: „55-mA Current Limit”);
   - J1701 pin 1 i LED-y.

   Razem ok. 0,5–1,1 A. Przy BRD_VIN = 12 V daje to ok. 0,25–0,55 A, czyli **2–3× limit 185 mA**. Przy 24 V wychodzi na granicy, przy 48 V jest OK.
4. **Zapas dla AMS1117:** +5V ≈ 4,45–4,55 V, a dropout AMS1117 to ok. 1,0–1,3 V (Inference, brak DS). Zapas na 3,3 V wynosi zatem 0–0,2 V, a przy większym prądzie przez D403 (większe Vf) i spadkach na ścieżkach może zabraknąć. MMS3 ma identyczną konfigurację i działa, ale przy mniejszym obciążeniu 5V.

**Rekomendacja:**

- Rozdzielić „lokalne 5V hata” od szyny ChainBus. Przetwornica U401 powinna zasilać tylko lokalne `+5V_HAT`, bez połączenia z pinami 3/5. Szynę ChainBus +5V hat używa najwyżej do drobnych odbiorników (≤ 125 mA), albo w ogóle.
- USB programatora (J1501) powinno zasilać wyłącznie ST-Link (STM32 + 3V3 programatora), a nie szynę systemową. Jeśli zasilanie z USB jest potrzebne, użyć idealnej diody lub load switcha z priorytetem.
- Rozważyć FB za diodą albo diodę idealną (np. LM74700 lub podobny), żeby odzyskać ok. 0,5 V zapasu.

**Weryfikacja:** Raw-file verified (netlista PCB). Wartości prądów to Inference.

### W2 — UART ChainBus niepodłączony; 4 błędy ERC (hier_label_mismatch)

- Linie UART ChainBus (J201/J202 piny 30/32) **nie dochodzą do U601**.
- Kanały A1/A2/B1/B2 bus-switcha U302 są wolne. Wariant jak w hacie One_Wire; rezystory R305/R306/R312/R313 usunięte.
- Arkusz MCU zawiera osieroconą etykietę hierarchiczną `Chainbus{UART}` poza arkuszem, w punkcie (27.96, 0.81). Stąd 4 błędy ERC `Chainbus{UART}`/`Chainbus_In{UART}`.
- Wolny jest tylko GPIO20. UART1 (GPIO24/25) obsługuje VCP ST-Linka, a GPIO21 to TOUCH_IRQ, więc pełny UART slave wymaga zwolnienia jednego pinu albo PIO.

**Decyzja do podjęcia:**

- jeśli UART slave nie jest potrzebny, usunąć martwe etykiety (czyste ERC);
- jeśli jest potrzebny, poprowadzić go **przez bus switch** (tak jak w szablonie), żeby nie obciążać wspólnej linii, gdy hat nie jest wybrany.

### W3 — Kwarc RP2350 (X602) poza rekomendacją DS; długie ścieżki z przelotkami

**Kwarc**

| Parametr | DS Table 597 (§8.2.1.1, s. 555): ABM8-272-T3 | Hat: YSX321SL |
|---|---|---|
| Pojemność obciążenia CL | 10 pF | 20 pF |
| ESR | ≤ 50 Ω | ≤ 80 Ω (12–15 MHz) |

Kondensatory C601/C618 33 pF i R611 1 kΩ na XOUT. CL ≈ 33/2 + pojemności pasożytnicze, czyli ok. 20–21 pF, a więc dobrane poprawnie pod ten kwarc.

DS ostrzega jednak: *„Any changes to crystal parameters risk instability … you will need to test the circuit over a range of temperatures”*. Większe CL i ESR przy tym samym 1 kΩ dają mniejszy zapas wzmocnienia: wolny lub niepewny start XOSC, szczególnie na zimno.

**Layout:** XIN ma 13,1 mm, XOUT 12,4 mm, **każda ścieżka z 2 przelotkami** (F→B→F). Pico 2 trzyma je poniżej ok. 3 mm na jednej warstwie. EMC CK-003 zgłasza XIN/XOUT w pobliżu J601.

**Rekomendacja:** ABM8-272-T3 (albo odpowiednik z CL 10 pF i ESR ≤ 50 Ω) z kondensatorami 15 pF jak w Pico 2. X602 przenieść bezpośrednio przy pinach XIN/XOUT, bez przelotek.

### W4 — TPS54560B: brak ceramiki VIN–GND przy pinie VIN (pętla „hot loop”), kopia MMS3

TPS54560B DS §10.1 (s. 39) wymaga:

- *„bypass the VIN pin to ground with a low-ESR ceramic bypass capacitor”*;
- *„minimize the loop area formed by the bypass capacitor connections, the VIN pin, and the anode of the catch diode”*.

Na hacie:

- Jedyna pojemność bezpośrednio VIN–GND to elektrolit C401, 17–18 mm od pinu VIN.
- Ceramika jest **w szeregu** (C402/C404/C406 + C408 do węzła `Cap_protec`, potem C403/C405/C407 + C409 do GND, z rezystorami równoważącymi R401/R402 24,9 kΩ). Leży 10–16 mm od pinu 2.
- Anoda D402 jest 7,3 mm od pinu SW.

Geometria jest **identyczna z MMS3** (U2/C38/C30/C32/C34/C49/D3, te same odległości), więc blok działa. To jednak źródło szpilek na VIN i SW oraz emisji (EMC SW-003 „Large hot loop”, SW-001 harmoniczne w paśmie 30–88 MHz). Przy 48 V szpilki zmniejszają zapas do VIN abs max 65 V (patrz W5).

**Rekomendacja:** dodać 1–2 kondensatory ceramiczne **100 V** (np. 100 nF 0603 + 1 µF 1206/1210 X7R) bezpośrednio między pin 2 VIN a GND/PowerPAD, przy anodzie D402. Pętla zmaleje z ok. 15–30 mm do ok. 3–5 mm. Ta sama poprawka przyda się w MMS3.

### W5 — TVS SMF58CA a VIN abs max TPS54560B = 65 V (bez zmian od poprzedniego przeglądu)

SMF58CA ma VBR 64,4–71,2 V i napięcie zaciskania Vc ≈ 93,6 V przy Ipp (Inference, brak DS). Napięcie zaciskania jest wyraźnie powyżej abs max 65 V (TPS54560B DS §6.1). Dioda chroni przed energią, ale nie przed przekroczeniem abs max przetwornicy. Rozwiązanie odziedziczone z MMS3.

Rozważyć niższy standoff (SMF48A / SMBJ48A, VBR ≈ 53 V) albo filtr LC lub rezystor na wejściu, o ile zakres pracy do 48 V na to pozwala. Alternatywa to przetwornica 80–100 V (np. LMR38020, który był w starszej wersji, według CHANGES.md).

### W6 — TPD12S016 (U801): brak 0,1 µF na 5V_OUT; VCC5V na dolnej granicy

- **5V_OUT** (sieć `HDMI_SUPPLY` → pin 18 HDMI) ma tylko R811/D803 i TP801. Typowa aplikacja TI (Fig. 15) i warunki testu TON/TOFF (C_LOAD = 0,1 µF) zakładają kondensator 0,1 µF na tym pinie. **Dodać 100 nF przy złączu.**
- **VCC5V** = +5V ≈ 4,45–4,55 V, a zalecany zakres to 4,5–5,5 V. Hat jest na granicy i przy obciążeniu może wyjść poniżej (patrz W1).

Na plus: pinout PW-24 zgadza się z DS, LS_OE jest podciągnięty przez R803 4,7 kΩ, a pull-upy DDC/CEC i pull-down HPD_B są wewnątrz układu, więc zewnętrzne nie są potrzebne.

### W7 — USB-C HMI (J1401): VBUS zawsze aktywne, brak Rp, ryzyko backfeedu

- R1401 (0 Ω z +5V do R1408/R1409 22 kΩ na CC1/CC2) jest **DNP**, więc hat nie wystawia Rp i nie identyfikuje się jako źródło (DFP).
- VBUS jest **na stałe** połączone z +5V, czyli z szyną ChainBus. To łamie zasadę „cold socket” z USB-C (VBUS dopiero po wykryciu Rd).
- Jeśli ktoś podłączy do J1401 PC albo ładowarkę (np. żeby wejść w BOOTSEL RP2350 przez USB), **VBUS komputera zostanie zwarte z szyną 5V systemu**. Po stronie hata nie ma diody ani przełącznika.
- R1402/R1405 22 kΩ (pull-down hosta) plus wewnętrzne pull-downy RP2350 w trybie hosta (SIE_CTRL.PULLDOWN_EN) dają równolegle ok. 9 kΩ, czyli poniżej minimum 14,25 kΩ ze specyfikacji USB. W firmware wyłączyć PULLDOWN_EN albo DNP R1402/R1405.
- R615/R616 mają **33 Ω**, a RP2350 DS (Table 1431) wymaga **27 Ω**: *„27Ω series resistor required for USB operation”*. Dla FS to drobiazg, ale warto trzymać się DS.

**Rekomendacja:** load switch z ograniczeniem prądu (np. TPS2051/TPS2553) sterowany z GPIO albo z detekcji CC, Rp 22 kΩ (1,5 A) albo 56 kΩ (default), osobne `+5V_HAT` (patrz W1).

### W8 — J601 (SWD 1×5, raster 1,27 mm, obsadzony) na stronie BACK

README wymaga *„wszystkie komponenty na FRONT”*. Z tyłu jest tylko męskie J201. J601 ma około 4 mm wysokości (korpus 1 mm + piny) i w stosie zderzy się z elementami na FRONT hata poniżej. Przy identycznym hacie pod spodem są tam tylko małe 0402 (C804, R1401, R1405, R1408), ale inne hat-y mogą mieć tam coś wyższego. W stosie złącze jest też praktycznie niedostępne.

**Rekomendacja:** przenieść J601 na FRONT albo zastąpić go padami Tag-Connect lub pogo (bez wysokości).

Pozostałe elementy na BACK to TP-y (płaskie), logo i J1601 (DNP). Te są OK.

### W9 — Wysokość stosu: elektrolity 10×10 mm

C401 i C420 (CP_Elec_10x10) mają około 10,2–10,5 mm wysokości.

**Założenie** (brak DS dla J201 C6332241 i J202 C41380407): gniazdo 2×16 SMD ma 8,5 mm, a korpus wtyku 2,5 mm. Odstęp między płytkami wynosi więc ok. 11,0 mm, a **zapas nad elektrolitami ok. 0,5–0,8 mm**. Każdy element na BACK hata powyżej (np. J601, patrz W8) albo tolerancja złączy może doprowadzić do kolizji.

Pozostałe elementy zmieszczą się bez problemu:

| Element | Wysokość |
|---|---|
| L401 MWSA1005S | ok. 5 mm |
| HDMI-001S | ok. 6 mm (rys. DS) |
| USB-C HX | 3,16 mm (DS) |

**Rekomendacja:** sprawdzić realne wysokości J201/J202. Rozważyć elektrolity 8×10 / 10×8 mm albo polimerowe (niższe i lepsze ESR), lub zestaw MLCC 100 V.

### W10 — Elementy za blisko krawędzi płytki (bez zmian od poprzedniego przeglądu)

Analizator PM-002 (odległość courtyardu od krawędzi):

| Element(y) | Odległość od krawędzi | Uwagi |
|---|---|---|
| C403, C405, C407, C409 | 0,34 mm | MLCC na szynie 48 V, w dużych obudowach |
| D1502 | 0,28 mm | |
| D301 | 0,42 mm | |
| D602, D603, D605, D802, D803, D1601, D1602, S602 | 0,85–0,88 mm | |

MLCC na 48 V przy krawędzi (V-cut lub frezowanie) mogą pęknąć przy separacji paneli. Pęknięty MLCC na VIN oznacza zwarcie i ryzyko przegrzania. **Rekomendacja:** MLCC ≥ 1–2 mm od krawędzi, orientacja równoległa do krawędzi. Przy okazji rozwiązuje to K4.

### W11 — Wisząca przelotka na węźle FB przetwornicy + wiszące ścieżki

DRC: `via_dangling` na `Net-(U401-FB)` w punkcie (89.287, 117.283). FB to węzeł wysokoimpedancyjny obok L401 i węzła SW, więc wisząca przelotka działa jak antena. **Usunąć.**

Wiszące końcówki ścieżek do posprzątania:

- `Chainbus.SDA` (138.33, 115.23);
- `GND` (81.79, 131.13);
- `HSTX.CLK−` (fragment 0,0008 mm);
- `+1V1` (140.14, 116.47).

### W12 — Higiena reguł i bibliotek

- `.kicad_pro` ustawia **`courtyards_overlap` = ignore**. Po włączeniu (na kopii) nie ma nakładań courtyardów, za to jest 8× `pth_inside_courtyard`:
  - pady J1601 (BACK, DNP) pod courtyardem U1601;
  - pad 21 USB901 w courtyardzie J601;
  - pad 3 J1701 w courtyardzie TP1701.

  Przywrócić tę regułę.
- `.kicad_dru` odwołuje się do strefy `GND_MAIN`, która nie istnieje (strefa nazywa się „main GND zone”), więc **te reguły nie działają**.
- Wzorzec netclass `*USB*` nie łapie `HMI.D±` ani `BOOT.D±`, więc idą jako Default 0,2 mm. TMDS są przypisane do `ETHERNET_100Ohm_diff`, choć istnieje `HDMI_100Ohm_diff` (parametry są te same). Kosmetyka, ale myli.
- ERC: `lib_symbol_mismatch` ×46. DRC: `lib_footprint_mismatch` dla C401, C420, U401; brak biblioteki `QRcode`.
- ERC:
  - konflikty power-out: FLG0102/FLG0201, FLG03/FLG0201, Q1601 C z FLG0101 (nadmiarowe PWR_FLAG);
  - `power_pin_not_driven` dla #PWR010 (VRM) i #PWR0603 (MCU);
  - `pin_not_driven` dla U1001 CLK (typ pinu w symbolu);
  - aliasy `VIN_CHAINBUS`/`VIN_BRD`, `PROG_SWD.~RST`/`RESET`, `STLINK.RX`/`UART_FLIP_TX`, `STLINK.TX`/`UART_FLIP_RX`.

### W13 — Sitodruk i montaż

- DRC: 65× `silk_over_copper`, 64× `silk_overlap`, 32× `silk_edge_clearance`; SK-001: opis na padzie C405.
- FD-001: **brak fiduciali**. Dodać 3 na FRONT, przydatne przy montażu maszynowym.
- VP-001: przelotki w padach 0402 (C1605, C501, C602, C608, C609, C610, C613, R1402, R1405, D1403 pad 3, U801 pad 6) oraz we wszystkich TP. Grozi wsiąkaniem cyny. Zamówić plugging/POFV albo odsunąć przelotki od padów.
- TE-001: test pointy ma 19 z 163 sieci. Brakuje m.in. RUN, QSPI_SS, +1V1, węzła 5 V przed diodą (`Net-(C414)`) i HPD.

---

## 4. Sugestie (niski priorytet)

| ID | Sugestia | Podstawa |
|---|---|---|
| S1 | Drugi kondensator 4,7 µF na +1V1 przy pinie 23 DVDD | RP2350 DS §6.3.8.1 |
| S2 | R615/R616: 27 Ω zamiast 33 Ω | RP2350 DS Table 1431 |
| S3 | Pull-up D+ ST-Linka przez tranzystor Q1601 (wtórnik z bazą z +5V: 10k/24,9k) daje D+ ok. 2,6–2,9 V, poniżej 3,0–3,6 V z noty 2 STM32 DS. Identycznie jak w MMS3 (działa). Rozważyć pull-up z +3V3 przez PNP albo bezpośrednio z GPIO. | STM32F103 DS, PDF s. 73; porównanie z MMS3 |
| S4 | QSPI: SCLK 27 mm (2 przelotki), IO0–IO3 21–26 mm, `QSPI_CS_SRAM` 30 mm (2 przelotki). Wystarcza dla ≤ 75–84 MHz. APS6404L przy 3,3 V: maks. 84 MHz (linear burst) / 109 MHz (wrapped). W firmware ograniczyć zegar QMI dla PSRAM. | APS6404L DS (s. 1–2) |
| S5 | Szerokość ścieżek VBUS do J1401 to 0,3 mm na odcinkach 2,4–2,5 mm (ekran pobiera 0,5–1 A). 0,3 mm przy 1 oz na zewnątrz to ok. 1 A przy ΔT = 10 °C. Poszerzyć do ≥ 0,6–1,0 mm albo poprowadzić polem miedzi. | IPC-2221 (Inference) |
| S6 | Clearance VIN_CHAINBUS (klasa PWR) to 0,15 mm, a stany przejściowe na 48 V sięgają ~94 V (Vc TVS). Rozważyć 0,2–0,3 mm dla tej klasy. | IPC-2221 (Inference) |
| S7 | ES-002: brak przelotki GND przy padzie GND D401 (TVS). Dodać 2 przelotki. | EMC ES-002 |
| S8 | Ujednolicić nazewnictwo etykiet (BOOT_D± / BOOT.D±, UART_FLIP_*). Pomoże to uniknąć błędów typu K1. | — |
| S9 | Uwaga do MMS3, nie do hata: w MMS3 EN U2 jest podłączone **bezpośrednio do BRD_VIN (12–48 V)**, a abs max EN TPS54560B to **8,4 V** (DS §6.1; §7.3 zaleca diodę Zenera). Hat słusznie zostawia EN pływający (wewnętrzny pull-up 1,2 µA, UVLO ok. 4,3 V). **Nie kopiować tego rozwiązania z MMS3.** | TPS54560B DS §6.1, §7.3 |

---

## 5. Zmiany względem poprzedniego przeglądu (`DESIGN_REVIEW_2026-12-10.md`, commit 34e686c)

| # | Ustalenie z 2026-12-10 | Stan dziś | Komentarz |
|---|---|---|---|
| 1 | Zamienione SPI MOSI/MISO | ✅ **Naprawione** | GPIO0 = MOSI (SPI0 RX), GPIO1 = CS, GPIO2 = SCK, GPIO3 = MISO (SPI0 TX) |
| 2 | Niepodłączony VSSA | ✅ **Naprawione** | U1601 pin 8 VSSA = GND |
| 3 | LED1 na GPIO20 | ✅ **Naprawione** | GPIO20 wolny |
| 4 | Literówka HDP | ✅ **Naprawione** | `MCU_COMP.HPD`; HPD_A źródłuje 3 mA, więc LED D603 przez 1 kΩ jest OK |
| 5 | +5V ≈ 4,5 V (FB przed diodą) | ⚠️ Otwarte | identyczne jak w MMS3 → W1, W6 |
| 6 | Źródło VBUS dla HMI USB | ⚠️ Zmienione | R1401 jest teraz DNP (brak Rp), VBUS dalej na stałe → W7 |
| 7 | Budżet mocy | ⚠️ Otwarte | → W1 |
| 8 | TVS a 65 V | ⚠️ Otwarte | odziedziczone z MMS3 → W5 |
| 9 | Za mało przelotek w EP U601 (4) | ✅ **Naprawione** | 9 przelotek 0,5/0,3 w EP (analizator liczy 11 z brzegowymi) |
| 10 | LED na SWCLK | ✅ **Naprawione** | D601 usunięta |
| 11 | Odległość od krawędzi | ⚠️ Otwarte | te same elementy → W10 |
| 12 | Wyjście AMS1117 tylko 10 µF ceramiczny | ℹ️ Zamknięte jako INFO | MMS3 ma identycznie (U15 + C24 10 µF 0603) i działa |
| 13 | Hot loop przetwornicy (EMC) | ⚠️ Otwarte | identyczne z MMS3 → W4 |
| — | **Korekta poprzedniego przeglądu:** fsw = 767 kHz i problem minimalnego czasu załączenia | ❌ Wycofane | Poprzedni przegląd użył wzoru dla TPS54560 (bez „B”). TPS54560B DS eq. 8: fsw = 92417 / RT^0,991, więc przy RT = 240 kΩ **fsw ≈ 404 kHz**. tON przy 48 V ≈ 280 ns, czyli ≫ tON,min 135 ns. Problemu nie ma. |
| — | **Nowe:** K1, K2, K3, K4, W2, W3, W8, W9, W11, W12 | 🆕 | wcześniej nie zgłoszone |

---

## 6. Podstawa weryfikacji

| Kategoria | Zakres |
|---|---|
| **Datasheet-verified** | **RP2350**: pinout QFN-60 (Fig. 2, Tab. 1431/1432), VREG §6.3.8 (s. 452–455), XOSC §8.2.1.1 Tab. 597 (s. 555), USB 27 Ω, GPIO/HSTX/SPI/I2C/UART funkcje. **STM32F103CB**: Table 5 (s. 28), USB pull-up, VDDA/VSSA. **TPS54560B** (SLVSF00): eq. 8 fsw, §6.1 abs max (VIN 65 V, EN 8,4 V), §10.1 layout. **TPD12S016** (SLLSE96F): pinout PW-24, 5V_OUT 55 mA, typowa aplikacja. **TPL5010** (SNAS651A): Table 2, tRSTn, §8.3.3. **APS6404L**: pinout SOP-8 (§3.1, s. 4), power-up §7 (CE# wysoko — R604 10 kΩ OK), zegary. **HX TYPE-C 16P**: tabela pinów, 3 A, wysokość 3,16 mm. **HDMI-001S**: rysunek, pinout standardowy. **YSX321SL**: CL 20 pF, ESR ≤ 80 Ω. |
| **Raw-file verified** | Pady i sieci z `.kicad_pcb` (pad_nets), geometria (pozycje, długości ścieżek, odległości kondensatorów, miedź na warstwach, strefy Eco1.User), DRC/ERC z KiCad CLI 10.0.8, porównanie bloków MMS3 i hata (ST-Link, VRM, AMS1117). |
| **Analyzer-derived** | EMC (60 ustaleń, risk score 31,0), DFM (tier advanced), PM-002, VP-001, FD-001, TE-001, odległości odsprzęgania, TV-001. |
| **Inference-only** | Parametry elementów bez DS: AMS1117 (dropout), SS510B/SS14 (Vf), SMF58CA (VBR, Vc), MMST3904, TPD2EUSB30, SN74CB3Q3245, M24C64, YSPI1050-100M/MWSA1005S, wysokości J201/J202. Szacunki prądów obciążenia, impedancji i indukcyjności ścieżek. |
| **W25Q128JV** | DS jest w `datasheets/`. Pinout SOIC-8 (CS, IO1, IO2, GND, IO0, CLK, IO3, VCC) jest zgodny ze standardem rodziny 25-xx i z APS6404L. Tabeli z DS nie ekstrahowano, więc to sprawdzenie zgodności, a nie pełna weryfikacja. |

---

## 7. Czego uczy MMS3 (wzorzec) i jak wypada na jego tle hat

| Parametr | MMS3 (działa) | HAT | Ocena |
|---|---|---|---|
| Wymiary, warstwy | 100×50 mm, 4 warstwy | 100×50 mm, 4 warstwy | = |
| Stackup | prepreg 0,21 mm, Cu wewn. 35 µm, 1,645 mm | prepreg ok. 0,21 mm, Cu wewn. 15,2 µm (0,5 oz) | OK, wewnętrzne warstwy to tylko GND |
| Przelotki | 0,5/0,3 (632 szt.) | 0,5/0,3 (409 szt.) | = (pierścień 0,1 mm → tier advanced, sprawdzony u producenta) |
| Min. ścieżka / odstęp | 0,12 / 0,12 mm | 0,15 / 0,12 mm | = lub lepiej |
| In1 | GND | GND | = |
| In2 | podzielona (+5V/+3V3/VDDA/GND/VBUS) | **ciągła GND** | ✅ hat lepiej (TMDS/USB mają stałą referencję) |
| Przetwornica | TPS54560B U2, RT 240k, FB 43k/8,2k przed D4 SS510B, L 10 µH, 5×22 µF, stos C_in + 24,9k | identyczna (U401 …), **identyczna geometria** | ✅ sprawdzony blok, ale W4/W5 dotyczą obu płytek |
| EN przetwornicy | **bezpośrednio do BRD_VIN (> 8,4 V abs max)** | pływający (poprawnie) | ✅ hat lepiej (S9) |
| LDO 3V3 | AMS1117 + 10 µF 0603 | to samo | = |
| ST-Link (STM32F103 + MMST3904 pull-up) | PA12 = D+ (poprawnie) | **PA11 → D+ (zamienione)** | ❌ K1 |
| Masa EP MCU | — | 9 przelotek w EP RP2350 | OK |
| DRC wzorca | 27 items_not_allowed, 13 courtyards_overlap, 4 hole_clearance, 4 malformed_courtyard, **20 rozbieżności schemat↔PCB**, niezacommitowane zmiany w git | 0 błędów, 0 rozbieżności | Zawartość dysku MMS3 ≠ 1:1 wyprodukowana płytka. „Sprawdzone” dotyczy koncepcji układów. |
| EMC risk score (heurystyka) | 14,5 | 31,0 | hat: VREG RP2350, kwarc, hot loop |
| ERC | 138 (83 lib_symbol_mismatch, 27 pin_to_pin…) | 215 (46 lib_symbol_mismatch, 4 błędy hier_label…) | podobna higiena |

Najważniejsze wnioski z MMS3:

1. DFM z przelotkami 0,5/0,3 i ścieżkami 0,12 mm jest produkcyjnie sprawdzony.
2. Blok TPS54560B + AMS1117 działa, ale jego słabości (hot loop, TVS, +5V po diodzie, EN w MMS3) przeszły na hata razem z nim.
3. Obwód ST-Link z MMS3 jest dobrym wzorcem, tylko trzeba go skopiować z poprawną parą PA11/PA12.

---

## 8. Drzewo zasilania

```
ChainBus J201/J202 (pass-through)
├── VIN_CHAINBUS = BRD_VIN 12–48 V (piny 9/11/13/15) ── limit 185 mA/hat
│     ├── D401 SMF58CA (TVS)                          [W5]
│     ├── C401 100 µF/80 V + stos C402–C409 (szereg) + R401/R402 24,9k   [W4, K4, W10]
│     └── U401 TPS54560B, fsw ≈ 404 kHz, L401 10 µH, Cout 5×22 µF
│           └── Net-(C414) ≈ 4,995 V ── D403 SS510B ──┐
├── +5V (piny 3/5) = SZYNA SYSTEMOWA ◄────────────────┘  ≈ 4,45–4,55 V   [W1]
│     ├── ◄── D1502 SS14 ◄── J1501 VBUS (USB programatora)  [W1 backfeed]
│     ├── U101 AMS1117-3.3 ──► +3V3
│     ├── J1401 VBUS (ekran HMI, na stałe)                    [W7]
│     ├── U801 TPD12S016 VCC5V ──► 5V_OUT (≤ 55 mA) ──► HDMI pin 18  [W6]
│     ├── J1701 pin 1 (dotyk)
│     └── baza Q1601 (pull-up USB ST-Link)
├── +3V3 (AMS1117)
│     ├── U601 RP2350: IOVDD, USB_OTP_VDD, ADC_AVDD, QSPI_IOVDD, VREG_VIN (C616)
│     │     └── VREG (L601 3,3 µH) ──► +1V1 DVDD (C605 4,7 µF + 4×100 nF)   [K3]
│     │     └── VREG_AVDD przez R609 33 Ω + C617 4,7 µF
│     ├── U1601 STM32F103 (ST-Link), U1001 W25Q128, U1201 APS6404L
│     ├── U1102 TPL5010, U302 SN74CB3Q3245, U501 M24C64, U801 VCCA
│     └── J1701 pin 2
└── +12V stby: tylko przelotowo J201↔J202 (ścieżki 0,3 mm)
```

**Budżet szacunkowy (Inference):**

| Szyna | Odbiorniki | Prąd |
|---|---|---|
| +3V3 | RP2350 + PSRAM + flash ok. 70–110 mA; STM32 ok. 30 mA; LED-y, TPL5010, bus switch, EEPROM | ok. 120–180 mA |
| +5V | AMS1117 (0,12–0,18 A) + ekran (0,3–0,9 A) + 5V_OUT (≤ 0,055 A) + dotyk | ok. 0,5–1,1 A |

Przeliczenie na BRD_VIN (η ≈ 85 %):

| BRD_VIN | Prąd z VIN | Ocena wobec limitu 185 mA |
|---|---|---|
| 12 V | 0,25–0,55 A | ❌ |
| 24 V | 0,12–0,27 A | ⚠️ |
| 48 V | 0,06–0,14 A | ✅ |

---

## 9. Przegląd schematu (z datasheetami)

### 9.1 RP2350 (U601, QFN-60) — mapa pinów

Pinout zgadza się z DS Fig. 2. Kluczowe piny: 46 VREG_AVDD, 47 VREG_PGND, 48 VREG_LX, 49 VREG_VIN, 50 VREG_FB, 51 USB_DM, 52 USB_DP, 55–60 QSPI, 61 EP = GND.

| GPIO | Funkcja w projekcie | Zgodność z DS | Uwagi |
|---|---|---|---|
| 0 / 1 / 2 / 3 | Chainbus MOSI (SPI0 RX) / CS (SPI0 CSn) / SCK / MISO (SPI0 TX) | ✅ | slave SPI, poprawka z #1 |
| 4 / 5 | Chainbus SDA / SCL (I2C0) | ✅ | |
| 6 / 7 | I2C1 SDA/SCL → TPD12S016 SDA_A/SCL_A (DDC) | ✅ | |
| 8 | SRAM CS (QMI CS1n), R604 10 kΩ pull-up, R610 0 Ω | ✅ | CE# wysoko przy starcie (APS6404L §7) |
| 9 | MCU_COMP.HPD + R601 1 kΩ + D603 | ✅ | |
| 10 | HDMI_CT_HPD | ✅ | |
| 11 | LED2 (R614 1 kΩ + D605) | ✅ | |
| 12–19 | HSTX: CLK−/+, D0−/+, D1−/+, D2−/+ | ✅ | HSTX tylko na GPIO12–19; polaryzacja spójna |
| 20 | wolny | — | jedyny wolny pin (W2) |
| 21 | TOUCH_IRQ (R1701 10 kΩ pull-up) | ✅ | |
| 22 / 23 | WD_WAKE / WD_DONE (R608 1 kΩ + D602) | ✅ | K2 |
| 24 / 25 | UART1 TX → STM32 PA3 (USART2_RX) / UART1 RX ← PA2 | ✅ | krzyżowanie poprawne (VCP ST-Linka) |
| 26–29 | SPI1 SCK/TX/RX/CSn → J1701 (dotyk), R1702 10 kΩ na CS | ✅ | |
| QSPI_SS | R603 10 kΩ pull-up, R602 0 Ω, BOOTSEL S601 przez R605 1 kΩ | ✅ | |
| RUN | R606 10 kΩ, S602, TPL5010 RSTn (R1102 0 Ω), ST-Link PB0 (R1608 22 Ω) | ✅ / ❌ K2 | |
| SWD | SWCLK: R1609 (PA5) i R1602 (PB13); SWDIO: R1603 (PB14), R1605 100 Ω → PB12 | ✅ | standardowy układ ST-Link V2 |

Odsprzęganie +3V3 i +1V1 jest kompletne (pkt 10.10).

### 9.2 Regulator rdzenia RP2350 — wartości

| Element | Hat | Wymaganie DS §6.3.8.2 | Ocena |
|---|---|---|---|
| L601 | AOTA-B201610S3R3-101 (3,3 µH, z oznaczeniem polaryzacji) | ten sam rekomendowany element | ✅ |
| C_IN | C616 4,7 µF | ≥ 4,7 µF | ✅ |
| C_OUT | C605 4,7 µF | 4,7 µF ±20 % | ✅ wartość / ❌ położenie (K3) |
| Filtr AVDD | R609 33 Ω + C617 4,7 µF | wg Fig. 22 | ✅ |
| Drugi 4,7 µF przy DVDD pin 23 | brak | zalecany | S1 |

### 9.3 Kwarce

- **X602** (12 MHz, RP2350): 33 pF/33 pF + R611 1 kΩ. Dobrane pod CL 20 pF kwarcu, ale sam kwarc odbiega od DS (W3).
- **Y1601** (8 MHz, STM32): CL 20 pF, 33 pF. ✅

### 9.4 Pamięci QSPI

W25Q128JV (U1001) i APS6404L (U1201) siedzą na wspólnych IO0–IO3 i SCLK, z osobnymi CS (QSPI_SS / GPIO8 = CS1n). Pinout APS6404L sprawdzony z DS (s. 4):

| Pin | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Funkcja | /CE | SIO1 | SIO2 | VSS | SIO0 | SCLK | SIO3 | VDD |

✅ zgodne z U1201.

Odsprzęganie C1001 i C1201 (100 nF) jest w odległości 1,4–2,1 mm. ✅

### 9.5 USB RP2350 → HMI (J1401)

- Pin 52 USB_DP → HMI_D+ → R616 → HMI.D+ → A6/B6. Pin 51 USB_DM → R615 → A7/B7. ✅
- ESD: D1403 TPD2EUSB30 przy złączu. Jej etykiety D+/D− są zamienione, ale układ jest symetryczny, więc bez znaczenia.
- Uwagi: W7, S2.

### 9.6 Watchdog TPL5010 → K2

### 9.7 Programator ST-Link (U1601 STM32F103CB)

Porównanie pin po pinie z U700 w MMS3: poza numeracją elementów różnice są tylko trzy.

1. **PA11/PA12 ↔ D−/D+ zamienione (K1).**
2. USB wychodzi bezpośrednio na USB-C J1501 z Rd 5,1 kΩ na CC1/CC2 (✅ urządzenie). W MMS3 idzie przez hub CH334P.
3. PA2/PA3 (USART2) jest podłączone do UART1 RP2350 (VCP).

Pozostałe elementy są OK:

- PA0 dzielnik 10k/10k (T_VCC);
- BOOT0 100 kΩ do GND;
- NRST 100 kΩ + 100 nF;
- PC13 10 kΩ pull-down;
- USB 33 Ω;
- VDDA/VSSA zgodnie z DS (*„VDDA and VSSA must be connected to VDD and VSS”*).

### 9.8 HDMI (USB901 + U801 TPD12S016)

- Złącze HDMI-001S: TMDS na pinach 1/3/4/6/7/9/10/12, CEC 13, SCL 15, SDA 16, GND 17, +5V 18, HPD 19 (standard typu A). ✅
- Tor TMDS: GPIO → 220 Ω (R612, R619–R625) → złącze + pady ESD TPD12S016.
- 220 Ω szeregowo z terminacją 50 Ω do 3,3 V w odbiorniku daje ok. 10 mA, czyli wahanie ok. 0,5 V. To typowa wartość dla DVI z HSTX (Inference). ✅
- DDC (I2C1) i CEC idą przez translator TPD12S016 (wewnętrzne pull-upy: 10 kΩ po stronie A, 1,75 kΩ po stronie B). ✅
- Uwagi: W6.

### 9.9 Dotyk / wyświetlacz SPI (J1701)

- SPI1 + IRQ + CS z pull-upami, zasilanie 5 V (pin 1) i 3V3 (pin 2). ✅
- Złącze kątowe wystaje 6,6 mm poza krawędź (celowo).

### 9.10 ChainBus: bus switch, EEPROM

- **ID EEPROM** (M24C64 pod 0x50): identyczny z szablonem. ✅
- **Bus switch** U302 SN74CB3Q3245: kanały SPI/I2C jak w szablonie, kanały UART niepodłączone (W2). README zabrania zmian w ChainBus, switchu i EEPROM. Usunięcie R305/R306/R312/R313 to wariant znany z hata One_Wire, ale warto to potwierdzić z autorem standardu.

### 9.11 Przetwornica TPS54560B — obliczenia (DS SLVSF00)

| Wielkość | Obliczenie | Wynik |
|---|---|---|
| Vout | 0,8 V × (1 + 43k/8,2k) | 4,995 V (przed D403) |
| fsw | 92417 / 240^0,991 (eq. 8) | **≈ 404 kHz** |
| tON przy 48 V | D ≈ 5,5/48,5 → 0,113 / 404 kHz | ≈ 280 ns ≫ 135 ns ✅ |
| ΔI_L przy 48 V | 5 × 43 / (48 × 10 µH × 404 kHz) | ≈ 1,1 A p-p (≈ 22 % dla 5 A; przy obciążeniu < 1 A przetwornica wchodzi w tryb pulse-skip lub Eco-mode — OK) |
| BOOT | C412 100 nF | ✅ |
| Kompensacja | 12k / 4,7 nF / 47 pF (jak w MMS3, sprawdzona) | ✅ |
| EN | pływający (wewnętrzny pull-up, UVLO ok. 4,3 V) | ✅ |

### 9.12 AMS1117 (U101)

- Wejście C101 10 µF, wyjście C102 10 µF 0603 oraz łącznie 24 kondensatory na +3V3. Identycznie jak w MMS3, działa (INFO).
- Zapas napięcia według W1.

### 9.13 Podsumowanie ERC hata (KiCad 10.0.8)

215 naruszeń, w tym:

- 4 błędy `hier_label_mismatch` (W2);
- konflikty power-out PWR_FLAG;
- 2× `power_pin_not_driven`;
- `pin_not_driven` U1001 CLK;
- 46× `lib_symbol_mismatch`;
- aliasy etykiet (W12).

Żadne z nich nie wskazuje na błąd połączeń poza W2.

---

## 10. Przegląd layoutu PCB

### 10.1 Stackup, reguły, DFM

- Cztery warstwy: F.Cu (sygnały i pola) / In1 GND / In2 GND / B.Cu (sygnały, pola GND i +3V3).
- 191 footprintów, 409 przelotek 0,5/0,3 mm, 9 stref.
- DFM według analizatora: **tier advanced**. Min. ścieżka 0,15 mm, min. odstęp 0,12 mm, pierścień przelotki 0,1 mm.
  - Próg JLCPCB standard to pierścień 0,125 mm, odstęp 0,127 mm, przelotka 0,45 mm.
  - Próg advanced to 0,1 / 0,1 / 0,35.
  - Według `standards-compliance.md` (tabela JLCPCB, zweryfikowana 2025-01) wymaga to klasy advanced, czyli tych samych parametrów co w MMS3, która została już wyprodukowana. ✅
- Netclassy: TMDS 0,15/0,12 (≈ 100–110 Ω różnicowo przy prepregu 0,21 mm, εr 4,4 — Inference). ✅ USB jak w W12.
- `min_copper_edge_clearance` = 0,5 mm (DRC czyste).

### 10.2 Rozmieszczenie i mechanika

| Aspekt | Stan | Ocena |
|---|---|---|
| Obrys 100×50, otwory H101–H104 | zgodne z szablonem | ✅ |
| J202 (żeńskie) na FRONT, J201 (męskie) na BACK, pozycja (130, 97) | zgodne z README | ✅ |
| Strefa DIN/mounting (Eco1.User) | 9 elementów w strefie | ❌ K4 |
| Elementy na BACK | J601 obsadzony, J1601 DNP, TP-y, logo | ⚠️ W8 |
| Wysokość stosu | elektrolity 10×10 przy ok. 11 mm odstępu | ⚠️ W9 |
| Odległość od krawędzi | MLCC 48 V 0,34 mm, D1502 0,28 mm | ⚠️ W10 |
| Złącza I/O | USB901, J1401, J1501, J1701 wysunięte poza krawędź (celowo) | ✅ (PM-002 to fałszywy alarm) |
| LED-y i przyciski przy krawędzi | ok. 0,85 mm od krawędzi | ✅ zgodnie z README (prawa krawędź) |
| Courtyardy | reguła wyłączona; po włączeniu 0 nakładań, 8× pth_inside_courtyard | ⚠️ W12 |

### 10.3 Regulator rdzenia RP2350 → K3 (szczegóły i tabela pomiarów w sekcji 2)

### 10.4 Przetwornica TPS54560B (U401) — porównanie z DS §10.1 i z MMS3

Wycinki: `img/crop_vrm_top.png`, `img/crop_vrm_in1.png`, `img/crop_vrm_bot.png`.

| Wymaganie DS §10.1 | Hat (= MMS3) | Ocena |
|---|---|---|
| Ceramika VIN–GND przy pinie VIN | brak (tylko szeregowy stos 10–16 mm i C401 17 mm) | ⚠️ W4 |
| Mała pętla C_in – VIN – anoda diody | duża (anoda D402 7,3 mm od SW) | ⚠️ W4 |
| GND do PowerPAD, wiele przelotek pod IC | **15 przelotek** (TV-001: „adequate 15/9”) | ✅ |
| SW: dioda i L blisko, mała powierzchnia | D402 katoda 5,9 mm od SW; L401 obok; strefa `Net-(C414)` F.Cu 45 mm² | ⚠️ / OK |
| RT blisko IC | tak (jak w MMS3) | ✅ |
| Węzeł FB | dzielnik blisko, **wisząca przelotka na FB** | ⚠️ W11 |
| Odsprzęganie wyjścia | 5×22 µF 0805 w rzędzie przy L401 | ✅ |

### 10.5 Masa, płaszczyzny, stitching

- In1 i In2 to ciągła GND („main GND zone” na 4 warstwach). TS-DET: 234 przelotki stitching GND.
- Dodatkowe pola: GND (F+B, kilka obszarów), +5V (F+B, 22 mm²), VIN_CHAINBUS (F+B, 53 mm²), +3V3 (B.Cu, 80 mm²), `Net-(C414)` (F.Cu).
- Ciągłość: connectivity_graph pokazuje GND, +3V3, +5V i +1V1 bez wysp, DRC 0 niepołączonych. ✅
- Brak keepoutów (rule areas). Wycięcie pod L601 jest wymagane (K3), a strefa DIN powinna być rule area (K4).
- EMC GP-001 „Programmer/CLK 75 % pokrycia płaszczyzną” dotyczy krótkiego (5,3 mm) zegara SWD przy krawędzi pola. Ryzyko niskie.

### 10.6 TMDS / HDMI (HSTX → USB901)

Wszystkie pary idą **na F.Cu, bez przelotek**, nad ciągłą GND na In1, szerokością 0,15 mm. ✅

| Para | + [mm] | − [mm] | Skew wewnątrz pary | Ocena |
|---|---|---|---|---|
| CLK | 17,50 | 18,19 | 0,69 mm (ok. 4,5 ps) | ✅ |
| D0 | 16,50 | 16,32 | 0,19 mm | ✅ |
| D1 | 15,89 | 16,01 | 0,11 mm | ✅ |
| D2 | 16,28 | 15,90 | 0,37 mm | ✅ |

- Rozrzut między parami to 1,9 mm (ok. 12 ps). Przy DVI 252–372 Mb/s (UI 2,7–4 ns) budżet skewu wewnątrz pary (0,15 UI ≈ 400–600 ps) jest spełniony z ogromnym zapasem.
- Rezystory 220 Ω są przy U601 (strona GPIO ok. 2–3 mm), a pady ESD U801 przy złączu. ✅
- Uwaga: XT-001 „close spacing” na parach różnicowych to zamierzone sprzężenie, czyli fałszywy alarm.

### 10.7 USB

| Para | Długość | Przelotki | Szerokość | Skew |
|---|---|---|---|---|
| HMI.D± | 33,5 / 33,9 mm (z odcinkiem MCU) | 2 + 2 | 0,2 mm | 0,45 mm |
| BOOT.D± | ok. 11,9 mm | 2 + 2 | 0,2 mm | ≈ 0 |

Dla USB Full-Speed (12 Mb/s) impedancja i długości nie są krytyczne. ✅ Jedyny błąd to K1, logiczny, nie geometryczny.

RP-001 zgłasza zmiany warstw bez przelotek GND. Ponieważ obie warstwy wewnętrzne to GND, a w pobliżu jest gęsty stitching, ryzyko jest niskie. Mimo to warto dodać przelotkę GND przy każdej parze przelotek sygnałowych HMI.D±.

### 10.8 QSPI → S4

Długości 21–30 mm z przelotkami na SCLK, IO3 i CS_SRAM. Do ok. 84 MHz akceptowalne.

### 10.9 Kwarce → W3

RP2350: XIN 13,1 mm i XOUT 12,4 mm, po 2 przelotki. STM32: Y1601 blisko. ✅

### 10.10 Odsprzęganie — odległość najbliższego kondensatora od pinu zasilania

| Układ | Piny | Najbliższy kondensator | Ocena |
|---|---|---|---|
| U601 +3V3 | 1, 11, 20, 30, 38, 44, 45, 49, 53, 54 | 1,2–3,0 mm | ✅ |
| U601 +1V1 | 6 / 23 / 39 / 50 | 2,9 / 1,9 / 2,5 / 2,4 mm (100 nF) | ✅ (ale K3: C_OUT) |
| U601 VREG_AVDD | 46 | C617 3,5 mm | ✅ |
| U1601 STM32 | 1, 9, 24, 36, 48 | 0,9–2,4 mm | ✅ |
| U1001 / U1201 | 8 | 1,4 / 2,1 mm | ✅ |
| U801 | VCC5V 11 / VCCA 24 | 1,8 / 0,9 mm | ✅ |
| U302, U501, U1102 | VCC | 1,2 / 1,4 / 1,1 mm | ✅ |
| U101 AMS1117 | IN / OUT | 2,1 / 2,2 mm | ✅ |

### 10.11 Ścieżki zasilające

| Sieć | Szerokości | Ocena |
|---|---|---|
| +5V | 0,2–1,0 mm + pola | odcinki 0,2 mm tylko do małych odbiorników (U801 VCC5V, R1615, R801) ✅; VBUS J1401 0,3 mm → S5 |
| VIN_CHAINBUS | 0,6 mm + pola (0,2 mm tylko do TP401, C408, R401) | przy 185 mA ✅; clearance → S6 |
| +3V3 | 0,2–0,6 mm + pole B.Cu | ✅ |
| GND | płaszczyzny | ✅ |

### 10.12 DRC (KiCad 10.0.8, bez ponownego wylania stref)

- 0 błędów, 0 niepołączonych elementów, 0 rozbieżności z schematem.
- 170 ostrzeżeń:
  - sitodruk: 161;
  - 4× track_dangling, 1× via_dangling na FB (W11);
  - 3× lib_footprint_mismatch;
  - brak biblioteki QRcode.

---

## 11. EMC (pre-compliance, heurystyka — to nie jest wynik pomiaru)

Risk score **31,0** (MMS3: 14,5), 60 ustaleń. Najważniejsze po triage:

| Reguła | Ustalenie | Triage |
|---|---|---|
| SW-003 / SW-001 | duża pętla hot loop U401, harmoniczne w paśmie 30–88 MHz | **realne** → W4 |
| (ręcznie) | VREG RP2350: długa ścieżka LX, daleki C_OUT | **realne** → K3 |
| CK-003 | XIN/XOUT i SWCLK przy J601, HSTX przy J601/USB901 | XIN/XOUT realne (W3); HSTX przy złączu HDMI jest oczekiwane; J601 to nie kabel I/O |
| GP-001 / RP-002 | Programmer/CLK 75 % pokrycia, kilka sieci 88–95 % | niskie ryzyko (krótkie i wolne sygnały) |
| RP-001 | brak przelotek GND przy zmianie warstw (≈ 40 sieci) | niskie ryzyko (In1 i In2 = GND, gęsty stitching); warto dla HMI.D± |
| XT-001 | bliskie prowadzenie par różnicowych i SPI | pary: zamierzone; TOUCH MOSI/SCK i HPD/LED2: pomijalne |
| ES-001 / ES-002 | D401 daleko od J202, brak przelotki GND | D401 to TVS wejścia przetwornicy, a nie ESD złącza; dodać przelotkę (S7) |

---

## 12. Termika (estymacja ręczna — analizator pominął, bo brak danych mocy i MPN)

| Element | Założenie | Straty | ΔT (szac.) | Ocena |
|---|---|---|---|---|
| U401 TPS54560B | 5 V / 0,75 A, VIN 24 V, η ≈ 85 % | ok. 0,3 W (IC) | +10–15 °C (PowerPAD, 15 przelotek) | ✅ |
| D402 SS510B (dioda swobodna) | Vf ≈ 0,5 V × 0,75 A × (1 − D) | ok. 0,3 W | +20–30 °C (SMB) | ✅ |
| D403 SS510B (OR) | 0,5 V × 0,75 A | ok. 0,38 W | +30–40 °C | ⚠️ obserwować |
| U101 AMS1117 | (4,5 − 3,3) V × 0,15 A | ok. 0,18 W | +11–16 °C (SOT-223) | ✅ |
| U601 RP2350 | ok. 0,1–0,2 W | — | niewielkie (EP + 9 przelotek) | ✅ |
| C401 / C420 (elektrolity) | w sąsiedztwie D402/D403/L401 (C420 ok. 8 mm od D403) | — | — | żywotność zależy od temperatury; preferować 105 °C / long-life |

---

## 13. Fałszywe alarmy analizatora (odrzucone lub obniżone)

- **SS-001** („MPN coverage 2/59”): wszystkie elementy mają pole **LCSC** (238 wpisów), więc pokrycie zamówieniowe jest pełne. Analizator szuka tylko pola MPN.
- **PM-002 overhang** USB901/J1401/J1501/J1701: celowe wysunięcie złączy krawędziowych.
- **Sieci jednopinowe `/Interboard_connector/Chainbus.*`**: analizator nie scala aliasów busów. Prawdą odniesienia była netlista PCB.
- **XT-001** na parach TMDS/USB: zamierzone sprzężenie różnicowe.
- **CK-003** „blisko J601”: J601 to złącze serwisowe, a nie kabel I/O.
- **RP-001** (większość): obie warstwy wewnętrzne to GND, a w pobliżu jest gęsty stitching.
- **TV-001** U601 „11/9”: OK. W EP jest 9 przelotek, analizator liczy też brzegowe.
- **Thermal**: brak wyników to brak danych, a nie potwierdzenie problemu.
- **D1403 TPD2EUSB30**: zamienione etykiety D+/D− w symbolu, ale układ jest symetryczny.
- **Poprzedni przegląd**: fsw 767 kHz i problem tON,min (pkt 5).

---

## 14. Czego nie wykonano / ograniczenia

| Pozycja | Status | Wpływ |
|---|---|---|
| SPICE | **nie** (brak ngspice/LTspice/Xyce) | dzielniki i filtry sprawdzone rachunkiem |
| Analiza gerberów | **nie** (`jlcpcb/gerber` pusty) | brak kontroli plików produkcyjnych |
| Lifecycle audit | **nie** (projekt używa pól LCSC, nie MPN; nie wykonywano zapytań sieciowych) | dostępność części niesprawdzona |
| `analyze_thermal.py` | uruchomiony, ale pominął wszystkie elementy | zastąpiony estymacją ręczną (pkt 12) |
| Datasheety | brak dla: AMS1117, SN74CB3Q3245, M24C64, SS510B, SS14, SMF58CA, TPD2EUSB30, MMST3904, YSPI1050-100M/MWSA1005S, **J201/J202 (wysokość)** | te punkty to Inference |
| `deep_review.json` + gate | nie generowano | ustalenia z datasheetów są w raporcie z cytatami stron i sekcji |
| DRC z ponownym wylaniem stref | **nie** (`--refill-zones` niedostępne w CLI) | wyniki dotyczą stref zapisanych w pliku |
| Stan plików | KiCad miał projekt otwarty (`.lck`) | niezapisane zmiany nieuwzględnione |
| MMS3 jako wzorzec | PCB ma 20 rozbieżności z schematem i niezacommitowane zmiany | „sprawdzone” dotyczy koncepcji, nie każdego szczegółu pliku |
| Polaryzacja L601 | nie zweryfikowana automatycznie | sprawdzić ręcznie z DS Fig. 23/25 |
| SI/EMC | tylko geometria i heurystyki, bez symulacji pola ani pomiaru | — |
| Porównanie z szablonem PCB | szablon `MMS3_hat_templates` nie ma `.kicad_pcb` | porównanie tylko schematów |

---

## 15. Co jest zrobione dobrze

- Pełne routowanie, DRC bez błędów, pełna zgodność schemat↔PCB.
- Dwie ciągłe płaszczyzny GND (lepiej niż MMS3), 234 przelotki stitching.
- TMDS idealnie: jedna warstwa, bez przelotek, skew ≤ 0,7 mm, rezystory przy źródle, ESD przy złączu.
- Wszystkie piny zasilania układów mają odsprzęganie w odległości ≤ 3,5 mm.
- Poprawny pinout i mapowanie funkcji RP2350 (SPI0 slave, I2C0 slave, I2C1 DDC, HSTX, SPI1 dotyk, UART1 VCP).
- Pamięci QSPI poprawnie podłączone, z pull-upami CS (wymaganie power-up APS6404L).
- Przetwornica: sprawdzony blok z MMS3, 15 przelotek termicznych, poprawnie pozostawiony EN (lepiej niż w MMS3), poprawne obliczenia fsw i kompensacji.
- EP RP2350: 9 przelotek (poprawione).
- TPD12S016 użyty zgodnie z DS (LS_OE, wewnętrzne pull-upy, CEC, HPD).
- Sensowny podział: ST-Link na płytce, przyciski BOOTSEL i RUN, LED-y statusu, TP-y na kluczowych liniach programatora.
- Szybka reakcja na poprzedni przegląd: 7 z 13 punktów zamkniętych.

---

## 16. Plan działań (kolejność)

1. **K1:** zamienić BOOT_D+/BOOT_D− na U1601 (schemat + 2 ścieżki).
2. **K2:** R1102 → DNP albo zworka; opisać na sitodruku.
3. **K3:** przeprojektować okolicę U601: L601, C616, C605 i dodatkowy 4,7 µF według Fig. 23 Pico 2; wycięcie In1 pod L601/LX; AVDD z dala od LX; sprawdzić polaryzację L601.
4. **K4 + W10:** przenieść blok C402–C409, U401, D402 i R401/R402/R404 poza strefę DIN i ≥ 1 mm od krawędzi; strefę zrobić jako rule area.
5. **W1 + W7:** decyzja architektoniczna o 5V. Lokalne `+5V_HAT` z U401, bez łączenia z szyną ChainBus; USB J1501 tylko do programatora; load switch i Rp na J1401.
6. **W4:** ceramika 100 V bezpośrednio przy VIN/GND U401 (to samo warto zrobić w MMS3).
7. **W3:** kwarc ABM8-272-T3 + 15 pF, przy pinach, bez przelotek.
8. **W6:** 100 nF na 5V_OUT TPD12S016.
9. **W2:** UART ChainBus: podłączyć przez bus switch albo usunąć martwe etykiety.
10. **W8/W9:** J601 na FRONT (albo Tag-Connect); sprawdzić wysokości złączy; niższe elektrolity.
11. **W11–W13:** posprzątać DRC/ERC (wisząca przelotka na FB, courtyardy, `.kicad_dru`, biblioteki, sitodruk), dodać fiduciale, zaplanować via-in-pad.
12. Po zmianach: ponowny DRC/ERC z wylaniem stref, wygenerowanie gerberów i ich analiza (`analyze_gerbers.py`).

---

## 17. Pliki i odtwarzalność

Wszystko leży w `/home/choomek/Documents/adam/konar/kabelki/minimoducard3/review_2026-12-11/`:

- `analysis_hat/2026-12-11_0356/`: `schematic.json`, `pcb.json` (`--full --proximity`), `cross_analysis.json`, `emc.json`, `thermal.json`
- `analysis_mms3/2026-12-11_0356/`: ten sam zestaw dla MMS3
- `drc/`: `MMS3_hat_templates_drc.json`, `MMS3_hat_templates_erc.json`, `MMS3_drc.json`, `MMS3_erc.json`, `hat_court_drc.json` (z włączonymi courtyardami)
- `work_copy/`: kopie projektów używane przez KiCad CLI (oryginały nietknięte)
- `img/`: rendery warstw hata i MMS3 (200 / 600 dpi) i wycinki (`crop_u601_top.png`, `crop_vrm_*.png`), strony datasheetów
- `ds/`: teksty wyciągnięte z datasheetów (rp2350, tps54560b, tpd12s016, tpl5010, stm32f103, aps6404, hx_typec)
- `helpers/`: `h.py` (ładowanie JSON), `geo.py` (parser geometrii `.kicad_pcb`), `crop.py`
- `template_schematic.json`, `other_MMS3_hat_CH32V003.json`, `other_MMS3_Hat_One_Wire.json`: porównanie z szablonem i innymi hat-ami
