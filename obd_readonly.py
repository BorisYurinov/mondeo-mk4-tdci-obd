#!/usr/bin/env python3
# --------------------------------------------------------------------------------
# ELM327 - TECHNICKY VYNUCENE "JEN CTENI"
# Vytvoreno: 17.10.2026, pro projekt Mondeo OBD
#
# PRAVIDLO PROJEKTU: s autem se NIKDY nic nezapisuje ani nemaze (zadne mazani chyb,
# zadne zapisy do jednotek, zadne zmeny konfigurace). Tohle pravidlo je tu vynuceno
# primo v kodu: kazdy dotaz na auto prochazi funkci over_dotaz(), ktera propusti
# JEN povolene cteci sluzby. Cokoliv jineho vyhodi ReadOnlyViolation a na sbernici
# se vubec neobjevi. Nepouzivej knihovnu `obd` ani pyserial primo mimo tuhle vrstvu
# (knihovna `obd` umi CLEAR_DTC - proto je v tomto projektu jen na dekodovani).
#
# Povolene OBD-II sluzby (vsechny jsou cteci):
#   01 aktualni data, 02 snimky chyb, 03 ulozene chyby, 07 cekajici chyby,
#   09 informace o vozidle (VIN), 0A trvale chyby
# Povolene UDS sluzby (Ford diagnostika, cteci):
#   19 ReadDTCInformation, 22 ReadDataByIdentifier
# Povolene AT prikazy: konfigurace ADAPTERU (ne auta), vcetne ATSH (adresa jednotky).
#
# ZAKAZANE (ukazka, ne vycet - pravidlo je "povolene jsou jen vyse uvedene"):
#   04 smazani chyb, 08 rizeni systemu, 10 zmena diag. relace, 11 reset jednotky,
#   14 smazani DTC (UDS), 27 odemceni, 2E/2F zapis a rizeni, 31 rutiny, 34-37 prenos,
#   3E tester present, 85 vypnuti ukladani chyb, ATPP (zapis do pameti adapteru).
#
# Port /dev/ttyACM0 se neotevira (v nasem pripade tam visi jine zarizeni) - viz zakaz_port().
# --------------------------------------------------------------------------------

import os
import re
import time
from datetime import datetime

import serial

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")

POVOLENE_SLUZBY = {
    "01", "02", "03", "07", "09", "0A",   # OBD-II, cteni
    "19", "22",                            # UDS, cteni
}

# Nic neznameho se nezkousi: sluzba 22 pusti JEN identifikatory overene na nasem aute proti FORScanu.
# Na jinem aute (jiny motor, Euro 5) mohou znamenat neco jineho nebo neexistovat.
# Sluzba 19 pusti jen podfunkci 02 (chyby podle stavove masky).
POVOLENE_DID = {"FD89", "FD8A", "FD88", "FD87", "09E2"}
POVOLENE_19_PODFUNKCE = {"02"}

# Prefixy AT prikazu, ktere jen nastavuji adapter ELM327 (nic neposilaji do auta).
POVOLENE_AT = (
    "ATZ", "ATD", "ATE", "ATL", "ATS", "ATH", "ATSP", "ATTP", "ATDP", "ATDPN", "ATRV",
    "ATI", "AT@1", "AT@2", "ATAT", "ATST", "ATSH", "ATCRA", "ATCF", "ATCM", "ATCAF",
    "ATFCSH", "ATFCSD", "ATFCSM", "ATAL", "ATNL", "ATBD", "ATCS", "ATIGN", "ATPC", "ATRA",
)
ZAKAZANE_AT = ("ATPP", "ATWS", "ATFE")    # ATPP = zapis do pameti adapteru


class ReadOnlyViolation(Exception):
    """Pokus poslat do auta neco, co neni cteni."""


def zakaz_port(port):
    """Neotevirat porty jinych zarizeni."""
    real = os.path.realpath(port)
    if real == os.path.realpath("/dev/ttyACM0"):
        raise ReadOnlyViolation(f"Port {port} je na seznamu zakazanych - nepouzivat.")
    by_id = "/dev/serial/by-id"
    if os.path.isdir(by_id):
        for jmeno in os.listdir(by_id):
            if "xiao" in jmeno.lower() and os.path.realpath(os.path.join(by_id, jmeno)) == real:
                raise ReadOnlyViolation(f"Port {port} patri jinemu zarizeni ({jmeno}) - nepouzivat.")


def over_dotaz(dotaz):
    """Vrati cisty dotaz (velka pismena, bez mezer), nebo vyhodi ReadOnlyViolation."""
    d = dotaz.strip().upper().replace(" ", "")
    if not d:
        raise ReadOnlyViolation("Prazdny dotaz.")
    if d.startswith("AT"):
        if d.startswith(ZAKAZANE_AT):
            raise ReadOnlyViolation(f"Zakazany AT prikaz: {dotaz}")
        if not d.startswith(POVOLENE_AT):
            raise ReadOnlyViolation(f"Nepovoleny AT prikaz: {dotaz}")
        return d
    if not re.fullmatch(r"[0-9A-F]+", d) or len(d) % 2 != 0 or len(d) > 16:
        raise ReadOnlyViolation(f"Neplatny hex dotaz: {dotaz}")
    sluzba = d[:2]
    if sluzba not in POVOLENE_SLUZBY:
        raise ReadOnlyViolation(f"Sluzba {sluzba} neni cteci a je zakazana: {dotaz}")
    if sluzba == "22":
        if len(d) < 6 or d[2:6] not in POVOLENE_DID:
            raise ReadOnlyViolation(f"Identifikator {d[2:6]} neni na seznamu overenych (POVOLENE_DID): {dotaz}")
    if sluzba == "19" and d[2:4] not in POVOLENE_19_PODFUNKCE:
        raise ReadOnlyViolation(f"Podfunkce {d[2:4]} sluzby 19 neni povolena: {dotaz}")
    return d


class _ElmZaklad:
    """Spolecne: logovani a zpracovani odpovedi. Kazdy dotaz projde over_dotaz()."""

    def _init_log(self):
        os.makedirs(LOG_DIR, exist_ok=True)
        self.log_cesta = os.path.join(LOG_DIR, datetime.now().strftime("obd_%Y-%m-%d_%H-%M-%S.log"))
        self.log = open(self.log_cesta, "a", encoding="utf-8")

    def _zapis_log(self, smer, text):
        self.log.write(f"{datetime.now().strftime('%H:%M:%S.%f')[:-3]} {smer} {text!r}\n")
        self.log.flush()

    def posli(self, dotaz, cekat_s=8.0, log=True):
        """Posle JEDEN povoleny dotaz a vrati seznam radku odpovedi (bez '>' a prazdnych).
        log=False jen vypne zapis do souboru (pro casty polling), filtr over_dotaz() plati vzdy."""
        d = over_dotaz(dotaz)
        if log:
            self._zapis_log(">>", d)
        text = self._io(d, cekat_s)
        if log:
            self._zapis_log("<<", text)
        radky = [r.strip() for r in text.replace(">", "").splitlines()]
        return [r for r in radky if r and r != d]


class ElmReadOnly(_ElmZaklad):
    """ELM327 pres seriovy port (USB, nebo klasicky Bluetooth /dev/rfcomm0)."""

    def __init__(self, port, baud=38400, timeout=5.0):
        zakaz_port(port)
        self.port = port
        self.ser = serial.Serial(port, baud, timeout=timeout)
        self._init_log()

    def _io(self, d, cekat_s):
        self.ser.reset_input_buffer()
        self.ser.write((d + "\r").encode("ascii"))
        buf = b""
        konec = time.time() + cekat_s
        while time.time() < konec:
            kus = self.ser.read(self.ser.in_waiting or 1)
            if kus:
                buf += kus
                if b">" in buf:
                    break
        return buf.decode("ascii", errors="replace")

    def zavri(self):
        try:
            self.ser.close()
        finally:
            self.log.close()


class ElmBle(_ElmZaklad):
    """ELM327 pres Bluetooth Low Energy (GATT). Zapis do write_uuid, odpoved z notifikaci notify_uuid.
    Vyzaduje knihovnu bleak. Adaptér musi byt ODPOJENY od BlueZ (bluetoothctl disconnect), jinak nevysila."""

    def __init__(self, adresa, write_uuid, notify_uuid, najdi_s=20.0):
        import asyncio
        import threading
        from bleak import BleakClient, BleakScanner
        self._asyncio = asyncio
        self._buf = ""
        self._init_log()
        self._loop = asyncio.new_event_loop()
        self._vlakno = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._vlakno.start()
        self.write_uuid, self.notify_uuid = write_uuid, notify_uuid

        async def pripoj():
            dev = await BleakScanner.find_device_by_address(adresa, timeout=najdi_s)
            if dev is None:
                raise RuntimeError(f"Adapter {adresa} nenalezen (je zapojen a odpojen od BlueZ?)")
            self.client = BleakClient(dev, timeout=25.0)
            await self.client.connect()
            await self.client.start_notify(notify_uuid, self._notifikace)

        self._spust(pripoj(), 60)

    def _spust(self, coro, timeout):
        return self._asyncio.run_coroutine_threadsafe(coro, self._loop).result(timeout)

    def _notifikace(self, _handle, data):
        self._buf += bytes(data).decode("ascii", errors="replace")

    def _io(self, d, cekat_s):
        self._buf = ""

        async def piš():
            await self.client.write_gatt_char(self.write_uuid, (d + "\r").encode("ascii"), response=False)

        self._spust(piš(), 10)
        konec = time.time() + cekat_s
        while time.time() < konec and ">" not in self._buf:
            time.sleep(0.05)
        return self._buf

    def zavri(self):
        async def odpoj():
            try:
                await self.client.stop_notify(self.notify_uuid)
            except Exception:
                pass
            await self.client.disconnect()

        try:
            self._spust(odpoj(), 20)
        finally:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self.log.close()


def dekoduj_dtc(hex_data):
    """Z odpovedi na sluzbu 03/07/0A vyrobi kody typu P0670. hex_data = bajty bez hlavicky sluzby."""
    kody = []
    pismena = "PCBU"
    for i in range(0, len(hex_data) - 3, 4):
        slovo = int(hex_data[i:i + 4], 16)
        if slovo == 0:
            continue
        kody.append(pismena[slovo >> 14] + f"{(slovo >> 12) & 0x3:X}" + f"{slovo & 0xFFF:03X}")
    return kody


def dekoduj_uds_1902(radky):
    """Odpoved na UDS 19 02 (ISO-TP pres CAN, ATH1 = s hlavickami radku '7E8...') -> [(kod, stav_hex)].
    Zpracuje jednu jednotku (prvni nalezenou hlavicku). Stavovy bajt: bit0 testFailed, bit1 failedThisCycle,
    bit2 pending, bit3 confirmed, bit4 notCompletedSinceClear, bit5 failedSinceClear, bit6 notCompletedThisCycle,
    bit7 warningIndicator (kontrolka)."""
    data = None
    delka = None
    hlavicka = None
    for r in radky:
        h = r.replace(" ", "").upper()
        if len(h) < 6 or not re.fullmatch(r"[0-9A-F]+", h):
            continue
        if hlavicka is None:
            hlavicka = h[:3]
        if h[:3] != hlavicka:
            continue
        telo = h[3:]
        typ = telo[0]
        if typ == "0":
            data = telo[2:2 + 2 * int(telo[1], 16)]
        elif typ == "1":
            delka = int(telo[1:4], 16)
            data = telo[4:]
        elif typ == "2" and data is not None:
            data += telo[2:]
    if delka is not None and data:
        data = data[:2 * delka]          # ISO-TP: zbytek posledniho ramce je jen vypln (napr. AA)
    if not data or not data.startswith("5902"):
        return []
    zaznamy = data[6:]                      # 59 02 <maska dostupnosti>
    vysl = []
    for i in range(0, len(zaznamy) - 7, 8):
        dtc, stav = zaznamy[i:i + 6], zaznamy[i + 6:i + 8]
        if dtc.upper().strip("0") == "" and stav == "00":
            continue
        kody = dekoduj_dtc(dtc[:4])
        if kody:
            vysl.append((kody[0] + (f"-{dtc[4:]}" if dtc[4:] != "00" else ""), stav))
    return vysl


if __name__ == "__main__":
    # Samotest: nic nepripojuje, jen kontroluje, ze zakazane veci jsou opravdu zakazane.
    ok_dotazy = ["ATZ", "ATE0", "ATSH7E0", "0100", "010C", "03", "07", "0A", "0902", "1902FF"]
    zakazane = ["04", "0800", "1001", "1003", "1101", "14FFFFFF", "2701", "2EF19001", "2F",
                "3101", "3E00", "8502", "ATPP01", "ATWS", "ATXYZ", "ZZ", "", "010",
                "22F190", "22DD01", "22", "1901FF", "190AFF", "1904FF"]
    chyby = 0
    for d in ok_dotazy:
        try:
            over_dotaz(d)
        except ReadOnlyViolation as e:
            print(f"CHYBA: mel projit, ale neprosel: {d!r} ({e})")
            chyby += 1
    for d in zakazane:
        try:
            over_dotaz(d)
            print(f"CHYBA: mel byt ZAKAZAN, ale prosel: {d!r}")
            chyby += 1
        except ReadOnlyViolation:
            pass
    for p in ("/dev/ttyACM0",):
        try:
            zakaz_port(p)
            print(f"CHYBA: port {p} mel byt zakazan")
            chyby += 1
        except ReadOnlyViolation:
            pass
    assert dekoduj_dtc("06700380C405") == ["P0670", "P0380", "U0405"], dekoduj_dtc("06700380C405")
    ukazka = ["7E8100F5902FF067000", "7E8212F0380002FC405", "7E822002FAAAAAAAAAA"]
    assert dekoduj_uds_1902(ukazka) == [("P0670", "2F"), ("P0380", "2F"), ("U0405", "2F")], dekoduj_uds_1902(ukazka)
    print("SAMOTEST OK" if chyby == 0 else f"SAMOTEST SELHAL ({chyby} chyb)")
