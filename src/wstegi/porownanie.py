"""Porównanie przebiegów: te same zapytania o sceny, odpowiedzi różnych modeli.

Liczy to samo co potok w kroku 2 i w pętlach korekcyjnych (granice scen, cytaty), ale dla
odpowiedzi z dowolnego katalogu. Tak sprawdzamy, czy pętle korekcyjne są potrzebne przy
danym modelu.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from .korekty import zweryfikuj_cytaty
from .modele import OdpowiedzSceny
from .sceny import normalizuj
from .tekst import wczytaj_rozdzialy


def statystyka(k, katalog: Path) -> dict:
    rozdzialy = {r.id: r for r in wczytaj_rozdzialy(k)}
    pliki = sorted(katalog.glob("sceny-*.json"))
    sceny_r, granice, ids = {}, Counter(), []
    for p in pliki:
        rid = p.stem.removeprefix("sceny-")
        r = rozdzialy[rid]
        odp = OdpowiedzSceny.model_validate_json(p.read_text(encoding="utf-8"))
        lista, popr = normalizuj(odp, r)
        granice["zmienione"] += popr.zmienione_granice
        granice["usuniete"] += popr.usuniete
        sceny_r[rid] = [{"od": s.od_akapitu, "do": s.do_akapitu,
                         "postacie": [x.model_dump() for x in s.postacie],
                         "motywy": [x.model_dump() for x in s.motywy]} for s in lista]
        ids.append(rid)
    cytaty = zweryfikuj_cytaty([rozdzialy[i] for i in ids], sceny_r)
    wynik = {"rozdzialy": ids, "sceny": sum(len(v) for v in sceny_r.values()), "granice": dict(granice)}
    for rodzaj in ("postacie", "motywy"):
        c = {s: n for (r, s), n in cytaty.items() if r == rodzaj}
        podane = sum(n for s, n in c.items() if s != "pusty")
        dobre = c.get("scena", 0) + c.get("rozdzial", 0)
        wynik[rodzaj] = {**c, "trafnosc": round(dobre / podane, 3) if podane else None}
    return wynik


def porownaj(k, katalogi: list[str]) -> None:
    for kat in katalogi:
        print(kat)
        print(json.dumps(statystyka(k, Path(kat)), ensure_ascii=False, indent=1))
