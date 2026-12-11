"""Pętle korekcyjne: sprawdzanie cytatów i łączenie duplikatów nazw.

Każda pętla przechodzi raz na całą książkę. Wzorowane na kontrolach jakości z crowdsourcingu:
model pracuje, a kod albo drugi model sprawdza jego wynik.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from . import prompty
from .llm import Klient, Zapytanie
from .modele import OdpowiedzDuplikaty

# ---------- Pętla 1: zmyślone cytaty ----------

_ZNAKI = str.maketrans({
    "„": '"', "”": '"', "“": '"', "«": '"', "»": '"', "‚": "'", "‘": "'", "’": "'",
    "–": "-", "—": "-", "\u00a0": " ",
})


def normalizuj_tekst(s: str) -> str:
    """Ujednolica cudzysłowy, myślniki, wielokropki i białe znaki. Litery zostają bez zmian."""
    s = s.translate(_ZNAKI).replace("…", "...").replace("*", "")
    return re.sub(r"\s+", " ", s).strip()


def normalizuj_cytat(s: str) -> str:
    # Model często dokleja albo ucina cudzysłów, myślnik dialogowy czy kropkę na brzegach.
    return normalizuj_tekst(s).strip(" \"'.,;:!?-")


def _trigramy(slowa: list[str]) -> set[tuple[str, ...]]:
    return {tuple(slowa[i:i + 3]) for i in range(len(slowa) - 2)}


def trigramy_tekstu(t: str) -> set[tuple[str, ...]]:
    return _trigramy(re.findall(r"\w+", t.lower()))


def status_cytatu(cytat: str, tekst_sceny: str, tekst_rozdzialu: str, trigramy_rozdzialu: set) -> str:
    """'pusty' | 'scena' | 'rozdzial' | 'zmieniony' | 'zmyslony'.

    Dosłowna zgodność (po ujednoliceniu interpunkcji) decyduje, czy cytat zostaje.
    'zmieniony' i 'zmyslony' oba odpadają; rozróżniamy je tylko do statystyki:
    zmieniony ma co najmniej 60% trójek słów obecnych w rozdziale.

    Wielkość liter nie ma znaczenia (cytat wycięty ze środka zdania model często zaczyna
    małą literą), więc teksty sceny i rozdziału przychodzą już zamienione na małe litery.
    """
    c = normalizuj_cytat(cytat).lower()
    if len(c) < 3:
        return "pusty"
    if c in tekst_sceny:
        return "scena"
    if c in tekst_rozdzialu:
        return "rozdzial"
    tri = trigramy_tekstu(c)
    if tri and len(tri & trigramy_rozdzialu) / len(tri) >= 0.6:
        return "zmieniony"
    return "zmyslony"


def zweryfikuj_cytaty(rozdzialy, sceny_rozdzialow) -> Counter:
    """Dopisuje `cytat_status` do postaci i motywów; niepotwierdzony cytat zastępuje None.

    `sceny_rozdzialow`: {id_rozdzialu: lista słowników scen}. Zwraca liczniki do statystyki.
    """
    licznik: Counter = Counter()
    for r in rozdzialy:
        akapity = [normalizuj_tekst(a) for a in r.akapity]
        tekst_r = " ".join(akapity).lower()
        tri_r = trigramy_tekstu(tekst_r)
        for s in sceny_rozdzialow[r.id]:
            tekst_s = " ".join(akapity[s["od"] - 1:s["do"]]).lower()
            for rodzaj in ("postacie", "motywy"):
                for e in s[rodzaj]:
                    st = status_cytatu(e["cytat"] or "", tekst_s, tekst_r, tri_r)
                    e["cytat_status"] = st
                    licznik[(rodzaj, st)] += 1
                    if st not in ("scena", "rozdzial"):
                        e["cytat_zly"] = e["cytat"] if st != "pusty" else None
                        e["cytat"] = None
    return licznik


# ---------- Pętla 2: duplikaty nazw ----------

def _lista(nazwy: Counter, konteksty: dict[str, list[str]]) -> str:
    wiersze = []
    for n, ile in sorted(nazwy.items(), key=lambda x: (-x[1], x[0])):
        kontekst = "; ".join(konteksty.get(n, [])[:3])
        wiersze.append(f"- „{n}” — {ile} scen" + (f"; {kontekst}" if kontekst else ""))
    return "\n".join(wiersze)


def zapytania_duplikatow(k, sceny: list[dict]) -> dict[str, tuple[Zapytanie, Counter]]:
    postacie, miejsca, motywy = Counter(), Counter(), Counter()
    kont_p: dict[str, list[str]] = defaultdict(list)
    kont_m: dict[str, list[str]] = defaultdict(list)
    rozdz_p: dict[str, list[str]] = defaultdict(list)
    for s in sceny:
        miejsca[s["miejsce"]] += 1
        if len(kont_m[s["miejsce"]]) < 2:
            kont_m[s["miejsce"]].append(f"{s['rozdzial']}: {s['tytul']}")
        for p in s["postacie"]:
            postacie[p["nazwa"]] += 1
            if s["rozdzial"] not in rozdz_p[p["nazwa"]]:
                rozdz_p[p["nazwa"]].append(s["rozdzial"])
            if len(kont_p[p["nazwa"]]) < 2:
                kont_p[p["nazwa"]].append(p["wyjasnienie"])
        for m in s["motywy"]:
            motywy[m["nazwa"]] += 1
    for n, r in rozdz_p.items():
        kont_p[n].insert(0, "rozdziały: " + ", ".join(r[:6]) + (" …" if len(r) > 6 else ""))

    naglowek = f"Książka: {k.autor}, „{k.tytul}”\n\n"
    return {
        "postacie": (Zapytanie("duplikaty-postacie", prompty.DUPLIKATY_POSTACI,
                               naglowek + "Nazwy postaci:\n" + _lista(postacie, kont_p),
                               OdpowiedzDuplikaty, max_tokens=64000, korekta=True), postacie),
        "miejsca": (Zapytanie("duplikaty-miejsca", prompty.DUPLIKATY_MIEJSC,
                              naglowek + "Nazwy miejsc:\n" + _lista(miejsca, kont_m),
                              OdpowiedzDuplikaty, max_tokens=64000, korekta=True), miejsca),
        "motywy": (Zapytanie("duplikaty-motywy", prompty.DUPLIKATY_MOTYWOW,
                             naglowek + "Nazwy motywów:\n" + _lista(motywy, {}),
                             OdpowiedzDuplikaty, max_tokens=64000, korekta=True), motywy),
    }


def mapa_z_grup(odp: OdpowiedzDuplikaty, wejscie: Counter) -> tuple[dict[str, str], Counter]:
    """Nazwa z wejścia → nazwa kanoniczna. Nazwy pominięte przez model zostają same."""
    mapa: dict[str, str] = {}
    slad: Counter = Counter()
    for g in odp.grupy:
        for w in g.warianty:
            if w not in wejscie:
                slad["wariant spoza wejścia"] += 1
            elif w in mapa:
                slad["wariant w dwóch grupach"] += 1
            else:
                mapa[w] = g.nazwa
    for n in wejscie:
        if n not in mapa:
            mapa[n] = n
            slad["nazwa pominięta przez model"] += 1
    return mapa, slad


def grupuj_duplikaty(k, kl: Klient, sceny: list[dict]) -> tuple[dict[str, dict[str, str]], dict]:
    zap = zapytania_duplikatow(k, sceny)
    odp = kl.wiele([z for z, _ in zap.values()])
    mapy, slady = {}, {}
    for rodzaj, (z, wejscie) in zap.items():
        mapy[rodzaj], slad = mapa_z_grup(odp[z.id], wejscie)
        slady[rodzaj] = {"nazw_przed": len(wejscie), "nazw_po": len(set(mapy[rodzaj].values())), **slad}
    return mapy, slady


def zastosuj_mapy(sceny: list[dict], mapy: dict[str, dict[str, str]]) -> Counter:
    """Podmienia nazwy na kanoniczne. Dwa warianty tej samej postaci w jednej scenie
    (np. „Stach” i „Wokulski”) scala w jeden wpis, zostawiając ważniejszy."""
    slad: Counter = Counter()
    for s in sceny:
        s["miejsce_oryg"] = s["miejsce"]
        s["miejsce"] = mapy["miejsca"].get(s["miejsce"], s["miejsce"])
        for rodzaj, mapa in (("postacie", mapy["postacie"]), ("motywy", mapy["motywy"])):
            wpisy: dict[str, dict] = {}
            for e in s[rodzaj]:
                e["oryg"] = e["nazwa"]
                e["nazwa"] = mapa.get(e["nazwa"], e["nazwa"])
                stary = wpisy.get(e["nazwa"])
                if stary is None:
                    wpisy[e["nazwa"]] = e
                else:
                    slad[f"scalone {rodzaj} w scenie"] += 1
                    lepszy, gorszy = (e, stary) if e["waznosc"] > stary["waznosc"] else (stary, e)
                    if lepszy["cytat"] is None and gorszy["cytat"] is not None:
                        lepszy["cytat"], lepszy["cytat_status"] = gorszy["cytat"], gorszy["cytat_status"]
                    wpisy[e["nazwa"]] = lepszy
            s[rodzaj] = sorted(wpisy.values(), key=lambda e: -e["waznosc"])
        if s["postacie"]:
            s["najwazniejsza"] = s["postacie"][0]["nazwa"]
    return slad
