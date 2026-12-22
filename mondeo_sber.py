#!/usr/bin/env python3
# --------------------------------------------------------------------------------
# Sber dat z Mondea pres BLE ELM327 ve stani (JEN CTENI)
# Vytvoreno: 22.12.2026. Ford Mondeo Mk4 2.0 TDCi (QXBA).
#
# Adaptér: BLE ELM327 (GATT fff0, zapis fff2, notifikace fff1), knihovny bleak a pyserial.
# MAC adaptéru:  export ELM_MAC=AA:BB:CC:DD:EE:FF
#
#   python3 mondeo_sber.py --minuty 7          # krok 1: napeti, chyby, rezim 01
#   python3 mondeo_sber.py --did                        # krok 2: 5 overenych DIDu
#   python3 mondeo_sber.py --dpf 180                    # tlak na DPF po dobu 180 s
#   python3 mondeo_sber.py --demo --minuty 0.1 # zkouska bez auta a bez Bluetooth
#
# Vse jde pres over_dotaz() z obd_readonly.py. DIDy se povoli jen v pameti tohoto
# behu s prepinacem --did, do souboru obd_readonly.py se nic nezapisuje.
# Vystup: logs/mondeo_<datum>_*.csv
# --------------------------------------------------------------------------------

import argparse
import csv
import os
import statistics
import subprocess
import time
from datetime import datetime

import obd_readonly as ro
BLE_WRITE = "0000fff2-0000-1000-8000-00805f9b34fb"
BLE_NOTIFY = "0000fff1-0000-1000-8000-00805f9b34fb"

MAC = os.environ.get("ELM_MAC", "")

# pid: (nazev, pocet bajtu, prepocet, jednotka)
PIDY = {
    "0C": ("otacky", 2, lambda v: v / 4, "ot/min"),
    "05": ("chladici_kapalina", 1, lambda v: v - 40, "C"),
    "10": ("maf", 2, lambda v: v / 100, "g/s"),
    "0B": ("map", 1, float, "kPa"),
    "33": ("baro", 1, float, "kPa"),
    "23": ("tlak_rail", 2, lambda v: v / 10, "bar"),
    "04": ("zatizeni", 1, lambda v: round(v * 100 / 255, 1), "%"),
    "49": ("pedal", 1, lambda v: round(v * 100 / 255, 1), "%"),
    "0F": ("nasavany_vzduch", 1, lambda v: v - 40, "C"),
    "42": ("napeti_pcm", 2, lambda v: v / 1000, "V"),
}
RYCHLE = ["0C", "10", "0B", "23", "04"]
POMALE = ["05", "33", "49", "0F", "42"]

# DID: (nazev, pocet bajtu, prepocet, hodnota z FORScanu 21.12.)
DIDY = {
    "FD8A": ("km od dokoncene regenerace", 2, lambda v: v / 10, "135,7 km"),
    "FD88": ("km od pokusu o regeneraci", 2, lambda v: v / 10, "100,2 km"),
    "FD89": ("prumerny interval regeneraci", 2, lambda v: v / 10, "664,5 km"),
    "FD87": ("nepovedene regenerace", 1, int, "0"),
    "09E2": ("tlak na DPF", 2, lambda v: round((v - 65536 if v > 32767 else v) / 80, 3), "0,8-1,0 kPa"),
}


class Demo(ro._ElmZaklad):
    """Falesny adapter pro zkousku bez auta. Filtr over_dotaz() plati stejne."""

    ODP = {"ATRV": "14.3V", "010C": "410C0C80", "0105": "41057B", "0110": "41100514", "010B": "410B64",
           "0133": "413364", "0123": "41230EA6", "0104": "41042D", "0149": "414900", "010F": "410F32",
           "0142": "414237DC", "1902FF": "7E8065902FF067000", "22FD8A": "62FD8A054D",
           "22FD88": "62FD8803EA", "22FD89": "62FD8919F5", "22FD87": "62FD8700", "2209E2": "7F2231"}

    def __init__(self):
        self._init_log()

    def _io(self, d, cekat_s):
        time.sleep(0.02)
        return self.ODP.get(d, "OK") + "\r>"

    def zavri(self):
        self.log.close()


def vyber_data(radky, prefix, bajtu):
    """Najde radek zacinajici prefixem a vrati (cislo, 'ok') nebo (None, stav)."""
    for r in radky:
        h = r.replace(" ", "").upper()
        if h.startswith(prefix) and len(h) >= len(prefix) + 2 * bajtu:
            return int(h[len(prefix):len(prefix) + 2 * bajtu], 16), "ok"
    text = " ".join(radky).upper()
    if not text:
        return None, "timeout"
    if "NODATA" in text.replace(" ", ""):
        return None, "NO DATA"
    if "7F" in text.replace(" ", "")[:2]:
        return None, "7F"
    return None, "jina odpoved"


def pripoj(demo):
    if demo:
        return Demo()
    subprocess.run(["bluetoothctl", "disconnect", MAC], capture_output=True, timeout=15)
    e = ro.ElmBle(MAC, BLE_WRITE, BLE_NOTIFY)
    e.posli("ATZ", cekat_s=4.0)
    return e


def nastav(e):
    for c in ("ATE0", "ATL0", "ATS0", "ATH0", "ATSP0"):
        e.posli(c, cekat_s=2.0)
    e.posli("0100", cekat_s=15.0)      # navazani protokolu
    e.posli("ATSH7E0", cekat_s=2.0)    # dal se ptame jen jednotky motoru


def cti_chyby(e):
    e.posli("ATH1", cekat_s=2.0)
    r = e.posli("1902FF", cekat_s=10.0)
    e.posli("ATH0", cekat_s=2.0)
    return r, ro.dekoduj_uds_1902(r)


def cesta(jmeno):
    os.makedirs(ro.LOG_DIR, exist_ok=True)
    return os.path.join(ro.LOG_DIR, f"mondeo_{datetime.now():%Y-%m-%d_%H-%M-%S}_{jmeno}.csv")


def dotaz(e, w, f, q, prefix=None, bajtu=0, prepocet=None, nazev=""):
    t0 = time.time()
    radky = e.posli(q, cekat_s=4.0)
    dt = round((time.time() - t0) * 1000)
    hodnota, stav = "", "ok"
    if q == "ATRV":
        try:
            hodnota = float(radky[-1].upper().rstrip("V"))
        except (IndexError, ValueError):
            stav = "jina odpoved" if radky else "timeout"
    else:
        cislo, stav = vyber_data(radky, prefix, bajtu)
        if cislo is not None:
            hodnota = prepocet(cislo)
    w.writerow([datetime.now().strftime("%H:%M:%S.%f")[:-3], q, nazev, hodnota, stav, " | ".join(radky), dt])
    f.flush()
    return hodnota, stav, " | ".join(radky), dt


def pid(e, w, f, p):
    nazev, bajtu, prepocet, _ = PIDY[p]
    return dotaz(e, w, f, "01" + p, "41" + p, bajtu, prepocet, nazev)


def krok1(e, minuty, demo):
    out = cesta("demo" if demo else "rezim01")
    print("Log:", out)
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cas", "dotaz", "nazev", "hodnota", "stav", "surova_odpoved", "ms"])
        print("ATRV:", dotaz(e, w, f, "ATRV", nazev="napeti_adapter")[0])
        surove, chyby = cti_chyby(e)
        w.writerow([datetime.now().strftime("%H:%M:%S"), "1902FF", "chyby", str(chyby), "ok", " | ".join(surove), ""])
        print("Chyby (kod, stav):", chyby)
        print("Surove:", surove)

        casy = [pid(e, w, f, "0C")[3] for _ in range(40)]
        print(f"Rychlost: prumer {statistics.mean(casy):.0f} ms, odchylka {statistics.pstdev(casy):.0f} ms, "
              f"cca {1000 / statistics.mean(casy):.1f} dotazu/s", flush=True)
        print("Loguji...", flush=True)

        konec = time.time() + minuty * 60
        i = 0
        while time.time() < konec:
            try:
                dotaz(e, w, f, "ATRV", nazev="napeti_adapter")
                for p in RYCHLE:
                    pid(e, w, f, p)
                pid(e, w, f, POMALE[i % len(POMALE)])
                i += 1
                time.sleep(0.1)          # sbernici nezahlcovat
            except ro.ReadOnlyViolation:
                raise
            except Exception as ex:      # vypadek BLE: zapsat a zkusit znovu
                w.writerow([datetime.now().strftime("%H:%M:%S"), "", "vypadek", "", "vypadek BLE", str(ex)[:80], ""])
                f.flush()
                print("Vypadek:", ex, flush=True)
                try:
                    e.zavri()
                except Exception:
                    pass
                time.sleep(5)
                try:
                    e = pripoj(demo)
                    nastav(e)
                except Exception as ex2:
                    print("Znovupripojeni selhalo:", ex2, flush=True)
    print("Hotovo:", out)
    return e


def krok2(e, demo):
    ro.POVOLENE_DID.update(DIDY)     # jen v pameti tohoto behu
    out = cesta("demo_did" if demo else "did")
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cas", "dotaz", "nazev", "hodnota", "stav", "surova_odpoved", "ms"])
        pid(e, w, f, "0C")
        for did in list(DIDY) + ["FD8A"]:      # FD8A na konci znovu pro kontrolu
            nazev, bajtu, prepocet, forscan = DIDY[did]
            h, stav, surove, _ = dotaz(e, w, f, "22" + did, "62" + did, bajtu, prepocet, nazev)
            if stav == "NO DATA":
                time.sleep(1)
                h, stav, surove, _ = dotaz(e, w, f, "22" + did, "62" + did, bajtu, prepocet, nazev)
            print(f"{did}  {nazev:32} surova: {surove:16} -> {h if h != '' else stav}   (FORScan: {forscan})")
            time.sleep(1)
    print("Hotovo:", out)


def mereni_dpf(e, sekundy, demo):
    ro.POVOLENE_DID.add("09E2")     # jen v pameti tohoto behu
    out = cesta("demo_dpf" if demo else "dpf")
    nazev, bajtu, prepocet, _ = DIDY["09E2"]
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cas", "dotaz", "nazev", "hodnota", "stav", "surova_odpoved", "ms"])
        konec = time.time() + sekundy
        print("Loguji DPF...", flush=True)
        while time.time() < konec:
            pid(e, w, f, "0C")
            dotaz(e, w, f, "2209E2", "6209E2", bajtu, prepocet, nazev)
            pid(e, w, f, "10")
            pid(e, w, f, "05")
            time.sleep(0.1)
    print("Hotovo:", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minuty", type=float, default=7)
    ap.add_argument("--did", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--dpf", type=float, default=0, help="sekundy mereni tlaku na DPF (DID 09E2)")
    a = ap.parse_args()
    if not a.demo and not MAC:
        ap.error("nastav promennou ELM_MAC (MAC adresa BLE adapteru)")
    e = pripoj(a.demo)
    try:
        nastav(e)
        if a.dpf:
            mereni_dpf(e, a.dpf, a.demo)
        elif a.did:
            krok2(e, a.demo)
        else:
            e = krok1(e, a.minuty, a.demo)
    finally:
        e.zavri()
        if not a.demo:
            subprocess.run(["bluetoothctl", "disconnect", MAC], capture_output=True, timeout=15)


if __name__ == "__main__":
    main()
