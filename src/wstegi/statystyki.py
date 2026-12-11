"""Ocena potoku: długość scen, trafność cytatów, typy granic scen.

Te same miary co w ewaluacji Story Ribbons (rozdz. 4.2 artykułu), żeby wyniki dało się
porównać: długość scen w akapitach, odsetek prawdziwych cytatów osobno dla postaci i motywów,
klasyfikacja powodów, dla których model zaczyna nową scenę.
"""

from __future__ import annotations

import statistics as st
from collections import Counter

from . import prompty
from .llm import Klient, Zapytanie
from .modele import TYPY_GRANIC, OdpowiedzGranice


def zapytanie_granic(k, sceny: list[dict]) -> Zapytanie:
    linie = [f"- {s['id']}: {s['powod']}" for s in sceny if s["nr"] > 1]
    tresc = f"Książka: {k.autor}, „{k.tytul}”\n\nPoczątki scen i powody podziału:\n" + "\n".join(linie)
    return Zapytanie("granice", prompty.GRANICE, tresc, OdpowiedzGranice, max_tokens=32000)


def typy_granic(k, kl: Klient, sceny: list[dict]) -> dict[str, str]:
    o = kl.jedno(zapytanie_granic(k, sceny))
    return {g.scena: g.typ for g in o.granice if g.typ in TYPY_GRANIC}


def _opis(wartosci: list[float]) -> dict:
    if not wartosci:
        return {"n": 0}
    return {"n": len(wartosci), "srednia": round(st.mean(wartosci), 1),
            "mediana": st.median(wartosci), "min": min(wartosci), "max": max(wartosci)}


def policz(rozdzialy, sceny: list[dict], cytaty: Counter, granice: dict[str, str],
           pokrycie: dict, duplikaty: dict, grupy: dict, scalenia: Counter) -> dict:
    pamietnik = {r.id for r in rozdzialy if "Pamiętnik" in r.tytul}
    akap = [s["do"] - s["od"] + 1 for s in sceny]
    akap_pam = [s["do"] - s["od"] + 1 for s in sceny if s["rozdzial"] in pamietnik]
    akap_nar = [s["do"] - s["od"] + 1 for s in sceny if s["rozdzial"] not in pamietnik]

    def trafnosc(rodzaj: str) -> dict:
        c = {st_: n for (r, st_), n in cytaty.items() if r == rodzaj}
        podane = sum(n for st_, n in c.items() if st_ != "pusty")
        prawdziwe = c.get("scena", 0) + c.get("rozdzial", 0)
        return {**c, "podane": podane, "prawdziwe": prawdziwe,
                "trafnosc": round(prawdziwe / podane, 3) if podane else None}

    typy = Counter(granice.values())
    wszystkie = sum(typy.values())
    typy_pam = Counter(t for sid, t in granice.items() if sid.rsplit("-S", 1)[0] in pamietnik)
    return {
        "rozdzialy": len(rozdzialy),
        "sceny": len(sceny),
        "akapity_na_scene": _opis(akap),
        "akapity_na_scene_pamietnik": _opis(akap_pam),
        "akapity_na_scene_narrator": _opis(akap_nar),
        "cytaty_postaci": trafnosc("postacie"),
        "cytaty_motywow": trafnosc("motywy"),
        "granice": {t: typy.get(t, 0) for t in TYPY_GRANIC},
        "granice_udzial": {t: round(typy.get(t, 0) / wszystkie, 3) if wszystkie else 0 for t in TYPY_GRANIC},
        "granice_pamietnik": {t: typy_pam.get(t, 0) for t in TYPY_GRANIC},
        "pokrycie": pokrycie,
        "duplikaty": duplikaty,
        "grupy": grupy,
        "scalenia_w_scenach": dict(scalenia),
    }
