"""Krok 3: streszczenia rozdziałów, postaci i miejsc (agregacja danych ze scen)."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from itertools import combinations

from . import prompty
from .korekty import mapa_z_grup
from .llm import Klient, Zapytanie
from .modele import (OdpowiedzDuplikaty, OdpowiedzMiejsca, OdpowiedzPostacie,
                     OdpowiedzRozdzialy, przytnij)

ROZDZIALOW_NA_ZAPYTANIE = 4
MAKS_PAR = 8
EPIZOD = "postacie epizodyczne"


def pary_w_rozdziale(sceny: list[dict]) -> Counter:
    """Ile scen dzielą pary postaci (współwystępowanie = krawędź sieci postaci)."""
    pary: Counter = Counter()
    for s in sceny:
        nazwy = sorted({p["nazwa"] for p in s["postacie"]})
        for a, b in combinations(nazwy, 2):
            pary[(a, b)] += 1
    return pary


# ---------- rozdziały ----------

def _opis_rozdzialu(r, sceny: list[dict], pary: Counter) -> str:
    w = [f"### Rozdział {r.id}: {r.nazwa}"]
    for s in sceny:
        postacie = ", ".join(f"{p['nazwa']} ({p['emocje']})" for p in s["postacie"])
        w.append(
            f"- Scena {s['id']} „{s['tytul']}” — {s['miejsce']}. {s['streszczenie']} "
            f"[konflikt {s['konflikt']:.1f}, ważność {s['waznosc']:.1f}, nastrój {s['nastroj']:+.1f}] "
            f"Postacie: {postacie or 'brak'}"
        )
    najwazniejsze = [p for p, _ in pary.most_common(MAKS_PAR)]
    w.append("Pary postaci do opisania relacji:")
    w += [f"- {a} | {b}" for a, b in najwazniejsze] or ["- (brak par)"]
    return "\n".join(w)


def zapytania_rozdzialow(k, rozdzialy, sceny_r: dict[str, list[dict]]) -> list[Zapytanie]:
    zap = []
    for i in range(0, len(rozdzialy), ROZDZIALOW_NA_ZAPYTANIE):
        paczka = rozdzialy[i:i + ROZDZIALOW_NA_ZAPYTANIE]
        tresc = f"Książka: {k.autor}, „{k.tytul}”\n\n" + "\n\n".join(
            _opis_rozdzialu(r, sceny_r[r.id], pary_w_rozdziale(sceny_r[r.id])) for r in paczka
        )
        zap.append(Zapytanie(f"rozdzialy-{paczka[0].id}", prompty.ROZDZIALY, tresc, OdpowiedzRozdzialy,
                             max_tokens=32000))
    return zap


def streszczenia_rozdzialow(k, kl: Klient, rozdzialy, sceny_r) -> dict[str, dict]:
    zap = zapytania_rozdzialow(k, rozdzialy, sceny_r)
    odp = kl.wiele(zap)
    wynik: dict[str, dict] = {}
    for o in odp.values():
        for s in o.rozdzialy:
            wynik[s.rozdzial] = {
                "streszczenie": s.streszczenie,
                "waznosc": przytnij(s.waznosc, 0, 1),
                "konflikt": przytnij(s.konflikt, 0, 1),
                "relacje": [r.model_dump() for r in s.relacje],
            }
    for r in rozdzialy:
        if r.id not in wynik:
            raise ValueError(f"Brak streszczenia rozdziału {r.id} w odpowiedziach")
    return wynik


# ---------- postacie ----------

def wystapienia(sceny: list[dict], rodzaj: str = "postacie") -> dict[str, list[tuple[dict, dict]]]:
    w: dict[str, list] = defaultdict(list)
    for s in sceny:
        for e in s[rodzaj]:
            w[e["nazwa"]].append((s, e))
    return w


def kandydaci_cytatow(wyst: list[tuple[dict, dict]], ile: int = 5) -> list[str]:
    """Cytaty sprawdzone w tekście, z najważniejszych wystąpień, bez powtórzeń."""
    wynik = []
    for s, e in sorted(wyst, key=lambda x: -x[1]["waznosc"]):
        if e["cytat"] and e["cytat"] not in wynik:
            wynik.append(e["cytat"])
        if len(wynik) == ile:
            break
    return wynik


def zapytanie_postaci(k, sceny: list[dict]) -> tuple[Zapytanie, dict[str, list[str]], list[str]]:
    wyst = wystapienia(sceny)
    glowne = [n for n, w in sorted(wyst.items(), key=lambda x: -len(x[1])) if len(w) >= 2]
    kandydaci = {n: kandydaci_cytatow(wyst[n]) for n in glowne}
    bloki = []
    for n in glowne:
        w = wyst[n]
        role = sorted(w, key=lambda x: -x[1]["waznosc"])[:4]
        linie = [f"### {n} — {len(w)} scen"]
        linie += [f"- {e['emocje']}: {e['wyjasnienie']}" for _, e in role]
        linie += [f"  Cytat {i}: „{c}”" for i, c in enumerate(kandydaci[n], start=1)]
        bloki.append("\n".join(linie))
    tresc = f"Książka: {k.autor}, „{k.tytul}”\n\n" + "\n\n".join(bloki)
    return (Zapytanie("postacie", prompty.POSTACIE, tresc, OdpowiedzPostacie, max_tokens=64000),
            kandydaci, glowne)


KOLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


def opisy_postaci(k, kl: Klient, sceny: list[dict]) -> dict[str, dict]:
    z, kandydaci, glowne = zapytanie_postaci(k, sceny)
    odp = kl.jedno(z)
    wyst = wystapienia(sceny)
    wynik: dict[str, dict] = {}
    for o in odp.postacie:
        if o.postac not in kandydaci:
            continue
        lista = kandydaci[o.postac]
        cytat = lista[o.cytat_nr - 1] if 1 <= o.cytat_nr <= len(lista) else None
        wynik[o.postac] = {
            "grupa": o.grupa.strip(), "opis": o.opis,
            "kolor": o.kolor if KOLOR.match(o.kolor) else None,
            "kolor_dlaczego": o.kolor_dlaczego, "cytat": cytat,
        }
    for n, w in wyst.items():
        if n not in wynik:  # epizody i postacie pominięte przez model
            s, e = max(w, key=lambda x: x[1]["waznosc"])
            wynik[n] = {"grupa": EPIZOD, "opis": e["wyjasnienie"], "kolor": None,
                        "kolor_dlaczego": "", "cytat": e["cytat"]}
    return wynik


def zapytanie_grup(k, opisy: dict[str, dict]) -> tuple[Zapytanie, Counter]:
    grupy = Counter(o["grupa"] for o in opisy.values() if o["grupa"] != EPIZOD)
    tresc = f"Książka: {k.autor}, „{k.tytul}”\n\nNazwy grup (liczba postaci):\n" + "\n".join(
        f"- „{g}” — {n}" for g, n in grupy.most_common())
    return Zapytanie("duplikaty-grupy", prompty.DUPLIKATY_GRUP, tresc, OdpowiedzDuplikaty,
                     max_tokens=8000, korekta=True), grupy


def scal_grupy(k, kl: Klient, opisy: dict[str, dict]) -> dict:
    """Pętla korekcyjna dla grup postaci (np. „Łęccy” i „rodzina Łęckich”)."""
    z, grupy = zapytanie_grup(k, opisy)
    mapa, slad = mapa_z_grup(kl.jedno(z), grupy)
    for o in opisy.values():
        o["grupa"] = mapa.get(o["grupa"], o["grupa"])
    return {"grup_przed": len(grupy), "grup_po": len(set(mapa.values())), **slad}


# ---------- miejsca ----------

def opisy_miejsc(k, kl: Klient, sceny: list[dict]) -> dict[str, dict]:
    po_miejscu: dict[str, list[dict]] = defaultdict(list)
    for s in sceny:
        po_miejscu[s["miejsce"]].append(s)
    kandydaci: dict[str, list[str]] = {}
    bloki = []
    for m, ss in sorted(po_miejscu.items(), key=lambda x: -len(x[1])):
        wyst = [(s, e) for s in ss for e in s["postacie"] + s["motywy"]]
        kandydaci[m] = kandydaci_cytatow(wyst, 5)
        linie = [f"### {m} — {len(ss)} scen"]
        linie += [f"- {s['rozdzial']}: {s['tytul']}" for s in sorted(ss, key=lambda s: -s["waznosc"])[:6]]
        linie += [f"  Cytat {i}: „{c}”" for i, c in enumerate(kandydaci[m], start=1)]
        bloki.append("\n".join(linie))
    tresc = f"Książka: {k.autor}, „{k.tytul}”\n\n" + "\n\n".join(bloki)
    odp = kl.jedno(Zapytanie("miejsca", prompty.MIEJSCA, tresc, OdpowiedzMiejsca, max_tokens=32000))
    wynik = {m: {"opis": "", "cytat": None} for m in po_miejscu}
    for o in odp.miejsca:
        if o.miejsce in kandydaci:
            lista = kandydaci[o.miejsce]
            wynik[o.miejsce] = {"opis": o.opis,
                                "cytat": lista[o.cytat_nr - 1] if 1 <= o.cytat_nr <= len(lista) else None}
    return wynik
