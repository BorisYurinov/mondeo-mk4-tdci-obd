# Co víme o Mondeu Mk4 2.0 TDCi (QXBA) a jak moc je to ověřené

Stav k 31. 12. 2026. Všechno je z **jednoho auta**: Ford Mondeo Mk4 liftback, 2.0 Duratorq TDCi QXBA (103 kW,
Euro IV, DPF – neoriginální filtr), vyrobeno 12/2007. Jinde může platit něco jiného.

**Stupně ověření**
- ✅ **ověřeno** – naše čtení porovnáno s FORScanem
- 🟡 **částečně** – odpovídá, ale porovnání nebo přepočet není úplný
- 👁️ **pozorováno** – vidíme v lozích z FORScanu, Ford to takto nepopisuje
- ❓ **hypotéza** – náš výklad, může být špatně

## Projekt
Vlastní jen-čtecí sledování DPF: malý počítač s Linuxem (Raspberry Pi) a levný Bluetooth LE adaptér ELM327.
Cíl je poznat za jízdy, že běží regenerace, a hlídat zanášení filtru. Nic se do auta nezapisuje.

## Údaje, které čteme
| co | dotaz | přepočet | stav |
|---|---|---|---|
| průměrný interval regenerací (ADBR) | `22 FD89` | (A·256+B)/10 km | ✅ |
| km od dokončené regenerace (DSLCR) | `22 FD8A` | (A·256+B)/10 km | ✅ |
| km od pokusu o regeneraci (DSLRT) | `22 FD88` | (A·256+B)/10 km | ✅ |
| tlak na DPF (DP_DPF) | `22 09E2` | signed 16 bit / 80 kPa | ✅ (dvě jízdy, ne souběžně) |
| km od smazání chyb (CLR_DIST) | `01 31` | A·256+B km | ✅ |
| nepovedené regenerace (NOFRE) | `22 FD87` | A | 🟡 vždy 0 |
| povel EGR (EGRVR) | `22 113C` | (A·256+B)/327,67 % | 🟡 viz [Povel EGR](#povel-egr-113c) |
| otáčky, rychlost, chladicí kapalina, MAF, MAP, barometr, tlak v railu, zatížení, pedál, nasávaný vzduch, napětí | režim `01` | standardní OBD-II | ✅ |
| chyby motoru | `19 02 FF` na `7E0` | – | ✅ (obecné `03`/`07` fordovské kódy neukázaly) |

## Kandidáti – odpovídají, ale ověřené nejsou
| DID | snad | přepočet (z komunity) | co jsme viděli |
|---|---|---|---|
| `FD94` | zanesení sazemi | odstranit nejvyšší bit, /4 | roste s km od regenerace (124 po 2 km, 1182 po 245 km), kolísá; potvrdí až regenerace |
| `051D` | teplota hlavy válců | A − 40 °C | 🟡 chodí prakticky jako chladicí kapalina |
| `FD18` | tlak klimatizace | A·12,16 kPa | 328–559 (zima) |
| `FD86` | průměr nepovedených regenerací | A | stále 3 |
| `168E` | teplota paliva v railu | neznámý | jen surová hodnota |
| `16F0` | velikost pneu | A·256+B | stále 819 |
| `FD16` | poloha lopatek turba (?) | neznámý | vztah k FORScanu je nelineární |
| `FD84` | saze (model) | (A·256+B)/4 | stále 419,25 – u nás bez užitku |

**Tento PCM nepodporuje** (`7F 22 31`): `1445`, `03F4`, `03F5`, `046C`, `03B8`. Jiný software jednotky nebo
motor Euro 5 je mít může.

**Neznáme DID:** teplota výfuku (EGT), nafta v oleji a další údaje, které FORScan ukazuje.

## Regenerace DPF (👁️ z logů FORScanu)
| fáze | DSLRT (`FD88`) | DSLCR (`FD8A`) |
|---|---|---|
| běžná jízda | roste | roste |
| začátek a průběh | **spadne na 0 a drží** | **stojí** na poslední hodnotě |
| konec, dokončená | začne počítat od 0 | **výrazně klesne** (na 0, jednou na 36,2) |
| konec, nedokončená | začne počítat od 0 | **neklesne** (jednou skočil z 303 na 379) |

`FD88` **drží přesně 0 po celou regeneraci** – ověřeno na třech regeneracích v lozích FORScanu:

| regenerace | `FD88` = 0 po dobu | ujeto | `FD8A` během ní | konec |
|---|---|---|---|---|
| A | 848 s | 28,8 km | stojí na 174,3 | dokončená, `FD8A` → 0 |
| B | 603 s | 19,8 km | stojí na 303,2 | nejspíš nedokončená, `FD8A` → 378,7 |
| C | 605 s | 15,5 km | stojí na 628,8 | dokončená, `FD8A` → 36,2 |

`FD8A` skočí na novou hodnotu až na úplném konci, asi 4 sekundy předtím, než `FD88` začne znovu počítat.

`FD88` se nuluje o 1–3 minuty dřív, než teplota před katalyzátorem překročí 500 °C, a znovu počítat začne až na konci.

- Trvá asi 10–15 minut (15–30 km), teplota před katalyzátorem vystoupí na 550–610 °C (běžně 200–400 °C).
- Volnoběh regeneraci nedokončí.
- Spouští ji výpočet sazí v řídicí jednotce, ne pevný počet km: viděli jsme start po ~355 km i na ~90 % průměru.
- ❓ ADBR se přepočítá po dokončené regeneraci a chová se jako průměr posledních asi tří intervalů.

**Nevyjasněno:** po jedné dokončené regeneraci skočil DSLCR na 36,2 km místo na 0; při nedokončené (B) DSLCR
poskočil z 303 na 379 km; jindy byl DSLRT o 0,5 km větší než DSLCR.

### Pravidla pro vlastní displej
1. `DSLRT = 0` → regenerace právě běží, nevypínat motor.
2. Chybějící data (`NO DATA`, výpadek) **nejsou nula** – ukázat „—“.
3. Nula hned po startu může znamenat, že minulá regenerace nedoběhla. „Běží“ hlásit, až když spadne z vyšší hodnoty.
4. Dokončení potvrdit podle výrazného poklesu DSLCR (nemusí to být přesně 0).
5. Když DSLRT začne počítat a DSLCR neklesl, regenerace nedoběhla.
6. Nečekat, že DSLCR během regenerace poroste. Stojící hodnota není výpadek dat.

Naše zařízení zatím žádnou regeneraci celou nezachytilo.

## Povel EGR (`113C`)
Přepočet **(A·256+B)/327,67 %**.

Teplý motor, mimo regeneraci, mediány:

| režim | FORScan `EGRVR` | naše `113C` | našich vzorků |
|---|---|---|---|
| volnoběh | 45 % | 46 % | 85 |
| zátěž 10–20 % | 34 % | 36 % | 18 |
| zátěž 20–30 % | 34 % | 40 % | 16 |
| zátěž 30–40 % | 25 % | 30 % | 7 |
| zátěž 40–50 % | 20 % | 26 % | 7 |
| zátěž 50–60 % | 14 % | 22 % | 8 |
| zátěž nad 80 % | 0 % | 0 % | 4 |
| nejvyšší hodnota | 98,43 % | 98,43 % (`62113C7DFC`) | |

🟡 **Proč ne ✅:** neměřeno současně, jen podobné jízdy. Ve středních zátěžích se čísla rozcházejí o 5–8 bodů
a vzorků je málo.

**Je to povel, ne skutečná poloha ventilu.** Zaseknutý ventil se z něj nepozná. DID pro polohu (`EGRVP_V`) neznáme.

### EGR jako příznak regenerace (👁️ z logů FORScanu)
Klidná jízda = teplý motor, přidaný plyn, zátěž 10–50 %, rychlost nad 30 km/h:

| | EGR na nule | souvislá nula déle než 10 s |
|---|---|---|
| při regeneraci (3 regenerace) | 97 % času | 35× |
| mimo regeneraci (6 logů) | asi 1 % času | nikdy, nejdéle 2 s |

❓ Zavřený EGR déle než 10 s při klidné jízdě tedy nejspíš znamená regeneraci. Hodí se jako druhé potvrzení
k `FD88` = 0. **Sám nestačí:** nulu ukazuje i při velké zátěži a často při brzdění motorem.

## Tlak na DPF a průtok vzduchu
Zanesení se pozná porovnáním tlaku **při stejném MAF** a teplotě. Meze jsou v [HODNOTY.md](HODNOTY.md), průběh kolem regenerace v [README](README.md).

| stav | nejvyšší naměřený tlak |
|---|---|
| starý ucpaný filtr | 107,4 kPa (nejspíš strop čidla); MAF jen 56 g/s |
| nový filtr, běžný provoz | 36,1 kPa (plný plyn, MAF 126 g/s, asi 200 km od regenerace) |
| nový filtr během regenerace | ~46 kPa (horké spaliny, není to porucha) |

**Samotné maximum nic neříká**, tlak závisí na průtoku vzduchu a na tom, kolik sazí je ve filtru. Při MAF kolem 100 g/s jsme
naměřili 12,6 kPa asi 90 km od regenerace a 23,5 kPa asi 220 km od ní. Normál a meze podle MAF: [HODNOTY.md](HODNOTY.md).

MAF: volnoběh 6–13 g/s, dálnice 25–40 g/s, nejvíc zatím naměřeno ~126 g/s. **Horní mez stanovená není**
(❓ odhad 120–150 g/s).

## Poučení z měření
- DP a MAF číst hned po sobě. Při čtení po ~14 s vycházel tlak nad 30 g/s o 25–45 % níž, po ~2,5 s sedí.
- Levný BLE ELM327 zvládne asi 5 dotazů za sekundu.
- U víceramcových odpovědí oříznout výplň `AA` podle délky z prvního rámce.
