# Všechny PIDy a DIDy: hodnoty, co je OK a co ne

**Auto:** Ford Mondeo Mk4 liftback, 2.0 Duratorq TDCi **QXBA** (1997 cm³, 103 kW při 4000 ot/min, common rail), Euro IV,
DPF (neoriginální, nový), 6st. manuál, vyrobeno 12/2007. Řídicí jednotka motoru `7E0` → `7E8`, HS-CAN 500 kbit/s.

**Odkud čísla jsou:** 16 logů z FORScanu s novým filtrem (přes 7 hodin běhu motoru) a 10 jízd s vlastním čtením
přes ELM327. Podzim a zima, léto zatím chybí.

**Meze nejsou od Fordu.** Sloupec „normál“ je naměřený na jednom zdravém autě. Sloupec „není OK“ je náš návrh
podle těchto dat a běžné praxe: znamená „podívej se na to pořádnou diagnostikou“, ne „je to rozbité“.

„Teplý motor“ = chladicí kapalina aspoň 70 °C. Hodnoty platí **mimo regeneraci**, rozdíly při ní jsou níže.

## Standardní PIDy (režim `01`)
| PID | co to je | přepočet | normál | není OK |
|---|---|---|---|---|
| `0C` | otáčky | (A·256+B)/4 | teplý volnoběh 796–823 | volnoběh mimo 750–850 déle než 30 s |
| `0D` | rychlost | A km/h | – | – |
| `05` | chladicí kapalina | A − 40 °C | po zahřátí 75–81, nejvíc 88 | přes 100; pod 70 po 15 min jízdy (termostat?) |
| `10` | průtok vzduchu (MAF) | (A·256+B)/100 g/s | volnoběh teplý 6–9, studený 8–14; plný plyn 79–126 | pod 70 při zátěži nad 90 % a nad 2200 ot. déle než 3 s |
| `0B` | tlak v sání (MAP), absolutní | A kPa | teplý volnoběh 95–99; plný plyn 198–241 | viz plnicí tlak |
| `33` | atmosférický tlak | A kPa | 95–101 | – |
| `0B` − `33` | plnicí tlak | – | plný plyn 110–147 kPa | pod 50 kPa při plném plynu a nad 1700 ot. déle než 3 s |
| `23` | tlak v railu | (A·256+B)/10 bar | teplý volnoběh kolem 287, někdy několik minut ~375; studený 394–413; plný plyn 1425–1600 | teplý volnoběh mimo 250–400 déle než 10 s; pod 1300 při plném plynu déle než 3 s |
| `04` | zatížení | A·100/255 % | volnoběh teplý 16–20, studený 21–37 | – |
| `49` | plynový pedál | A·100/255 % | 0 bez plynu | – |
| `0F` | nasávaný vzduch | A − 40 °C | venkovní teplota + pár °C | – |
| `42` | napětí na řídicí jednotce | (A·256+B)/1000 V | motor běží 14,0–14,7; prvních 10 s po startu 11,5–13,1 | pod 13,5 nebo nad 15,0 déle než 30 s |
| `1F` | čas od startu motoru | A·256+B s | – | – |
| `31` | km od smazání chyb | A·256+B km | roste s ujetými km | skok na 0 = někdo smazal chyby |

Jednotka hlásí podporu ještě u `01 1C 1E 20 21 2F 30 40 41 4A 4D 4E`, ty nečteme a hodnoty k nim nemáme.
**Nepodporuje:** `70` (turbo), `78` (teplota výfuku), `7A`–`7C` (DPF), `5C` (teplota oleje).

## Fordovy DIDy (služba `22` na `7E0`)
✅ ověřeno proti FORScanu · 🟡 částečně · ❓ jen kandidát

| DID | co to je | přepočet | jistota | normál | není OK |
|---|---|---|---|---|---|
| `FD8A` | km od dokončené regenerace (DSLCR) | (A·256+B)/10 | ✅ | nižší než `FD89` | víc než 1,5násobek `FD89`: regenerace dlouho nebyla |
| `FD88` | km od pokusu o regeneraci (DSLRT) | (A·256+B)/10 | ✅ | skoro stejné jako `FD8A`; **0 = regenerace běží** | výrazně méně než `FD8A`: poslední pokus nedoběhl |
| `FD89` | průměrný interval regenerací (ADBR) | (A·256+B)/10 km | ✅ | 346–798 | pod 300 |
| `FD87` | nepovedené regenerace (NOFRE) | A | 🟡 | 0 | víc než 0 |
| `09E2` | tlak na DPF (rozdíl) | signed 16 bit / 80 kPa | ✅ | podle MAF, tabulka níže | podle MAF, tabulka níže |
| `113C` | povel EGR (EGRVR) | (A·256+B)/327,67 % | 🟡 | teplý volnoběh ~46, lehká jízda 25–40, zátěž nad 80 % 0 | skutečnou polohu ventilu neukazuje |
| `051D` | teplota hlavy válců | A − 40 °C | 🟡 | jako chladicí kapalina, −2 až +3 | rozdíl nad 10 (návrh) |
| `FD94` | zanesení sazemi? | (A·256+B bez nejvyššího bitu)/4 | ❓ | tabulka níže | neznáme |
| `FD18` | tlak klimatizace | A·12,16 kPa | ❓ | v zimě 328–559 | neznáme |
| `FD86` | průměr nepovedených regenerací? | A | ❓ | stále 3 | neznáme |
| `16F0` | velikost pneu (otáčky na míli) | A·256+B | ❓ | 819 | – |
| `FD16` | poloha lopatek turba? | neznámý | ❓ | – | neznáme |
| `168E` | teplota paliva v railu? | neznámý | ❓ | – | neznáme |
| `FD84` | saze (model)? | (A·256+B)/4 | ❓ | stále 419,25, bez užitku | – |

**Tento PCM nepodporuje** (`7F 22 31`): `1445`, `03F4`, `03F5`, `046C`, `03B8`. Jiný software nebo Euro 5 je mít může.

### Tlak na DPF podle průtoku vzduchu (kPa)
Porovnávat jen při **stejném MAF** a ustálené jízdě. Jedno vysoké číslo při sešlápnutí plynu nic neznamená.

| MAF g/s | normál: medián (90 % hodnot) | není OK: déle než 30 s nad | pro srovnání: ucpaný filtr |
|---|---|---|---|
| 0–10 | 0,8 (0–1,9) | 2,2 | 24 |
| 10–15 | 1,7 (0,7–3,8) | 5,3 | 51 |
| 15–20 | 2,7 (0,8–5,6) | 6,1 | 51 |
| 20–30 | 3,4 (1,5–7,6) | 9,0 | 72 |
| 30–40 | 7,6 (2,4–11,0) | 12,8 | 95 |
| 40–60 | 10,1 (4,1–14,9) | 16,4 | 107 (nejspíš strop čidla) |
| 60–90 | 16,8 (8,3–26,6) | 29,5 | motor tolik vzduchu nenasál |
| 90–130 | 20,0 (11,8–29,5) | 33,2 | motor tolik vzduchu nenasál |

Normál zahrnuje čistý i zanesený filtr těsně před regenerací. Trvalá nula i za jízdy ukazuje spíš na vadné čidlo nebo hadičku.

### `FD94` podle km od poslední dokončené regenerace
| km od regenerace | 2 | 13 | 96 | 127 | 155 | 184 | 214 | 245 |
|---|---|---|---|---|---|---|---|---|
| `FD94` | 124 | 363 | 460 | 477 | 672 | 681 | 855 | 1182 |

❓ Dlouhodobě roste, během jízdy ale kolísá i dolů a zvedá ho ohřev motoru. Komunita uvádí pod 500 v pořádku a nad 1000
regeneraci. My jsme žádnou regeneraci s tímto DIDem ještě nezachytili.

### Průtok vzduchu (MAF) podle otáček a zátěže
Teplý motor, ustálená jízda, medián a v závorce 90 % hodnot, g/s:

| otáčky \ zátěž | 0–10 % | 10–30 % | 30–50 % | 50–70 % | 70–100 % |
|---|---|---|---|---|---|
| 700–1000 | 7 (6–9) | 6 (6–10) | 8 (6–12) | – | – |
| 1000–1500 | 24 (12–28) | 12 (8–18) | 17 (9–25) | 23 (14–29) | – |
| 1500–2000 | 29 (16–37) | 20 (14–28) | 26 (18–35) | 37 (29–49) | 54 (40–74) |
| 2000–2500 | 36 (23–46) | 28 (21–35) | 38 (30–45) | 48 (42–65) | 81 (66–94) |
| 2500–3300 | 52 (41–60) | 36 (30–42) | 42 (36–52) | 62 (52–75) | 105 (80–118) |

Při 0–10 % brzdí motor, proto je tam vzduchu víc. S ucpaným filtrem bylo maximum jen 56 g/s.

## Co je při regeneraci jinak (a je to v pořádku)
| hodnota | běžně | při regeneraci |
|---|---|---|
| `FD88` | roste | **0 po celou dobu** |
| `FD8A` | roste | stojí, na konci skočí na novou hodnotu |
| tlak na DPF při 60–90 g/s | medián 17 | medián 19, až 38 kPa |
| tlak na DPF při 90–130 g/s | medián 20 | medián 37, až 46 kPa |
| MAP při malé zátěži | 97–110 kPa | 70–85 kPa, tedy pod atmosférickým |
| MAF při 2000–2500 ot. a zátěži do 10 % | 36 g/s | 12 g/s |
| tlak v railu při malé zátěži | – | 380–450 bar |
| povel EGR při klidné jízdě | 25–40 % | 0 % (97 % času) |
| teplota výfuku (jen FORScan) | 200–450 °C | 550–640 °C |

Trvá asi 10–15 minut. Meze výše se při ní a ještě asi 2 minuty po ní nehodí použít.

## Co umí jen FORScan (DID neznáme)
| kanál | co to je | normál | není OK |
|---|---|---|---|
| `EGT` | teplota před katalyzátorem | 200–450 °C, regenerace 550–640 | nad 650 (návrh) |
| `EGRVP_V` | skutečná poloha EGR ventilu | zavřeno 1,00 V, otevřeno ~4,0 V, sleduje povel | vadný ventil: nezavřel pod 1,30 V, odchylka od povelu 6 % |
| `EGRTP_V` | klapka sání | otevřeno 4,34 V, při regeneraci se přivírá | – |
| `VANE_POS` | poloha lopatek turba | volnoběh ~98 %, jízda ~60–74 %, plná zátěž 40–70 % | s ucpaným filtrem trvale ~95 % i v zátěži |
| `EVFOLG` | odhad nafty v oleji | po výměně oleje 250–450 cm³ | ~980 cm³ = hláška o výměně oleje |
| `DPFDTBOL1`–`3` | doba přehřátí DPF | 0 s | cokoli nad 0 |
| `IAT2` | vzduch za intercoolerem | do 41 °C, při regeneraci až 70 °C | – |

## Chybové kódy
Číst `19 02 FF` na `7E0`, obecné `03`/`07` fordovské kódy neukázaly. Na našem autě jsou trvale `P0670` a `P0380`
(žhavení), ostatní hodnoty výše neovlivňují. S vadným EGR ventilem se objevil `P1335`, s ucpaným filtrem
`P2463`, `P242F` a `P244B`.

Jak moc je co ověřené a jak poznat regeneraci: [SOUHRN.md](SOUHRN.md).
