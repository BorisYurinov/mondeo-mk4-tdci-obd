# Ford Mondeo Mk4 2.0 TDCi (QXBA) – DPF a motorová data přes ELM327

Ověřené identifikátory (DID) a naměřené hodnoty z jednoho konkrétního auta. Sdílíme je, protože
pro Euro IV motor se veřejně skoro nic najít nedá.

**Souhrn všeho, co víme, a jak moc je to ověřené: [SOUHRN.md](SOUHRN.md)**

## Auto
| | |
|---|---|
| model | **Ford Mondeo Mk4** liftback, 1. generace Mk4 (vyrobeno 12/2007) |
| motor | **2.0 Duratorq TDCi, kód QXBA**, 1997 cm³, **103 kW / 140 k**, common rail |
| emise | **Euro IV**, s DPF (na našem autě neoriginální filtr) |
| převodovka | 6st. manuál |
| řídicí jednotka motoru | adresa `7E0` → `7E8`, HS-CAN 11 bit / 500 kbit/s |
| adaptér | levný Bluetooth LE ELM327 (hlásí `v2.1`); srovnání proti FORScanu |

**Na jiném motoru nebo roku výroby mohou DIDy znamenat něco jiného nebo neexistovat.** Zejména Euro 5 (DW10C) má jiné.

## Ověřené DIDy (služba `22` na `7E0`)
| DID | FORScan | význam | přepočet | jak ověřeno | příklad odpovědi |
|---|---|---|---|---|---|
| `FD89` | ADBR | průměrná vzdálenost mezi regeneracemi DPF | (A·256+B)/10 km | přesná shoda s FORScanem | `62FD8919F5` |
| `FD8A` | DSLCR | km od poslední dokončené regenerace | (A·256+B)/10 km | shoda s FORScanem | `62FD8A0573` = 139,5 km |
| `FD88` | DSLRT | km od posledního pokusu o regeneraci | (A·256+B)/10 km | shoda s FORScanem | `62FD880410` = 104,0 km |
| `FD87` | NOFRE | počet nepovedených regenerací | A | DID existuje, hodnota 0 sedí; nula sama přepočet nedokazuje | `62FD8700` |
| `09E2` | DP_DPF | tlak (rozdíl) na DPF | signed 16 bit / 80 kPa | ověřeno na jednom voze proti FORScanu, viz níže | `6209E2009B` = 1,94 kPa |

**Částečně ověřený:** `113C` = povel EGR (FORScan `EGRVR`), (A·256+B)/327,67 %, příklad `62113C3BEA` = 46,8 %.
Je to povel, ne skutečná poloha ventilu. Porovnání s FORScanem a využití při regeneraci: [SOUHRN.md](SOUHRN.md#povel-egr-113c).

### Jak je ověřen `09E2`
Na jednom voze (Mondeo Mk4 2.0 TDCi QXBA, 2007) se mediány tlaku v pásmech MAF shodují s FORScanem v celém
rozsahu pásem MAF 0–130 g/s. Čtení po ~2,5 s, hned po MAF. **Nešlo o souběžné měření** – porovnány dvě jízdy
po stejné trase. Pomalé čtení (po ~14 s) dávalo při vyšším MAF o 25–45 % méně, kvůli časovému posunu.

| MAF g/s | 20–30 | 90–130 |
|---|---|---|
| naše čtení `09E2`, medián kPa | 1,76 | 12,46 |
| FORScan `DP_DPF`, medián kPa | 1,83 | 12,37 |

## DIDy, které tento PCM nepodporuje
`1445`, `03F4`, `03F5`, `046C`, `03B8` – naše řídicí jednotka odpověděla `7F 22 31` (request out of range).
**Není to zákaz ani důkaz, že neexistují:** jiná verze softwaru jednotky nebo motor Euro 5 je mít může.

Významy a vzorce DIDů původně pocházejí z komunity, hlavně z vlákna
[TalkFord – Extra PIDs for 2.0 Duratorq](https://www.talkford.com/threads/extra-pids-for-2-0-duratorq-inside.234095/)
a z fóra ford-galaxy.cz. My je jen ověřili na našem autě.

## Standardní PIDy (režim `01`), na tomto autě
Podporované: `01 04 05 0B 0C 0D 0F 10 1C 1E 1F 20 21 23 2F 30 31 33 40 41 42 49 4A 4D 4E`.
DPF, EGT ani teplotu oleje přes obecné OBD auto nedává (`70`, `78`, `7A`–`7C`, `5C`).

| PID | veličina | naměřené normální hodnoty (FORScan) |
|---|---|---|
| `0C` | otáčky | volnoběh ~800 |
| `05` | chladicí kapalina | 75–78 °C za tepla |
| `10` | MAF | volnoběh ~13 g/s, maximum ~117 g/s |
| `0B` − `33` | plnicí tlak | maximum 1,25–1,47 bar |
| `23` | tlak v railu | volnoběh ~375 bar, maximum ~1590 bar |
| `04` | zatížení | volnoběh teplý 17–18 %, studený ~31 % |
| `42` | napětí PCM | za jízdy 14,2–14,75 V |

**Chyby:** obecné `03`/`07` fordovské kódy neukázaly. Fungovalo čtení `19 02 FF` na `7E0` (s `ATSH7E0`).

## Tlak na DPF podle průtoku vzduchu (FORScan `DP_DPF`, medián v kPa)
Srovnávat jen při stejném MAF a teplotě.

| stav filtru (MAF g/s →) | 10–20 | 20–30 | 30–40 | 40–60 | 60–80 | 80–100 |
|---|---|---|---|---|---|---|
| před regenerací | 5,3 | 8,6 | 12,1 | 15,7 | 23,2 | 31,5 |
| hned po dokončené regeneraci | 2,0 | 2,9 | 4,0 | – | – | – |
| den po dokončené regeneraci | 0,7 | 2,1 | 3,3 | 4,9 | 7,3 | 9,0 |

Naše měření přes `09E2` ve stání, motor 35–42 °C: ~800 ot. 1,54 kPa (MAF 9,4), ~1870 ot. 3,04 kPa (MAF 22,6).

## Regenerace (pozorováno ve FORScanu)
Trvá ~10–15 minut jízdy, teplota před katalyzátorem (EGT) 550–610 °C místo běžných 200–400 °C.
Po dokončené regeneraci spadne DSLCR na 0; DSLRT spadne na 0 už při pokusu.

## Rychlost adaptéru
~4,9 dotazu/s (205 ms ± 8 ms), 2050 dotazů bez chyby.

## Soubory
- `obd_readonly.py` – **filtr „jen čtení“**: pustí jen čtecí služby, ze služby 22 jen ověřené DIDy. Spuštění bez argumentů = samotest.
- `mondeo_sber.py` – logování PIDů, ověřených DIDů a tlaku DPF do CSV.
- `data/` – CSV se surovými odpověďmi a grafy z 22. 12. 2026.

```bash
pip install bleak pyserial
python3 obd_readonly.py
ELM_MAC=AA:BB:CC:DD:EE:FF python3 mondeo_sber.py --minuty 7
```

## Upozornění
Jen **čtení** – nic nezapisujeme, nemažeme chyby, nespouštíme rutiny. I tak vše používáte na vlastní
odpovědnost. Neprocházejte naslepo rozsahy DIDů a za jízdy se nevěnujte počítači.

## English summary
Verified UDS DIDs for **Ford Mondeo Mk4 2.0 TDCi QXBA (103 kW, Euro IV, DPF)**, ECU at `7E0`:
`FD89` avg. distance between DPF regenerations, `FD8A` distance since completed regeneration,
`FD88` distance since regeneration attempt (all `(A*256+B)/10` km), `FD87` failed regenerations (`A`),
`09E2` DPF differential pressure (signed16/80 kPa, checked against FORScan on one car, not simultaneously).
Partially verified: `113C` commanded EGR, `(A*256+B)/327.67` % (command, not actual valve position).
`1445`, `03F4`, `03F5`, `046C`, `03B8` are not supported by this particular ECU (`7F 22 31`). Read-only.

## Licence
MIT (kód i data). Viz `LICENSE`.
