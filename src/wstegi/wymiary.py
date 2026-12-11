"""Wymiary w języku naturalnym: „uszereguj według cechy” i „pokoloruj według kategorii”.

W Story Ribbons użytkownik wpisuje cechę w interfejsie, a model odpowiada na żywo. Strona
statyczna nie ma serwera, więc wymiary liczymy z góry, z listy w pliku konfiguracji.
"""

from __future__ import annotations

import hashlib
import re

from . import prompty
from .llm import Klient, Zapytanie
from .modele import OdpowiedzCecha, OdpowiedzKategoria, przytnij

MAKS_POSTACI = 40  # tyle postaci ocenia model; wizualizacja i tak pokazuje najczęstsze


def skrot(nazwa: str) -> str:
    ascii_ = re.sub(r"[^a-z0-9]+", "-", nazwa.lower().translate(str.maketrans("ąćęłńóśźż", "acelnoszz")))
    return ascii_.strip("-")[:30] or hashlib.md5(nazwa.encode()).hexdigest()[:8]


def najczestsze(sceny: list[dict], ile: int = MAKS_POSTACI) -> list[str]:
    from collections import Counter
    c = Counter(p["nazwa"] for s in sceny for p in s["postacie"])
    return [n for n, _ in c.most_common(ile)]


def zapytania_cechy(k, cecha, sceny: list[dict], tomy: list[str], postacie: set[str]) -> list[Zapytanie]:
    zap = []
    for tom in tomy:
        linie = []
        for s in sceny:
            if not s["rozdzial"].startswith(tom):
                continue
            obecne = [p for p in s["postacie"] if p["nazwa"] in postacie]
            if not obecne:
                continue
            linie.append(f"### {s['id']} „{s['tytul']}”: {s['streszczenie']}")
            linie += [f"- {p['nazwa']}: {p['emocje']}; {p['wyjasnienie']}" for p in obecne]
        tresc = f"Książka: {k.autor}, „{k.tytul}”\n\n" + "\n".join(linie)
        system = prompty.CECHA.format(nazwa=cecha.nazwa, opis=cecha.opis)
        zap.append(Zapytanie(f"cecha-{skrot(cecha.nazwa)}-{tom}", system, tresc, OdpowiedzCecha,
                             max_tokens=64000))
    return zap


def policz_ceche(k, kl: Klient, cecha, sceny, tomy) -> dict[str, dict[str, float]]:
    postacie = set(najczestsze(sceny))
    zap = zapytania_cechy(k, cecha, sceny, tomy, postacie)
    odp = kl.wiele(zap)
    wyniki: dict[str, dict[str, float]] = {}
    for o in odp.values():
        for s in o.sceny:
            wyniki[s.scena] = {p.postac: round(przytnij(p.wynik, 0, 1), 3)
                               for p in s.postacie if p.postac in postacie}
    return wyniki


def zapytanie_kategorii(k, kategoria, opisy: dict[str, dict], postacie: list[str]) -> Zapytanie:
    linie = [f"- {n}: {opisy[n]['opis']}" for n in postacie if n in opisy]
    tresc = f"Książka: {k.autor}, „{k.tytul}”\n\nPostacie:\n" + "\n".join(linie)
    system = prompty.KATEGORIA.format(nazwa=kategoria.nazwa, opis=kategoria.opis)
    return Zapytanie(f"kategoria-{skrot(kategoria.nazwa)}", system, tresc, OdpowiedzKategoria,
                     max_tokens=16000)


def policz_kategorie(k, kl: Klient, kategoria, opisy, sceny) -> dict:
    postacie = najczestsze(sceny)
    o = kl.jedno(zapytanie_kategorii(k, kategoria, opisy, postacie))
    przypisania = {p.postac: {"wartosc": p.wartosc, "dlaczego": p.dlaczego}
                   for p in o.postacie if p.postac in postacie and p.wartosc in o.wartosci}
    return {"wartosci": o.wartosci, "porzadkowa": o.porzadkowa, "przypisania": przypisania}
