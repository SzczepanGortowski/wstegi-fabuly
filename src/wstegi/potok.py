"""Potok: kolejne kroki od tekstu do pliku danych wizualizacji.

Kolejność (numery kroków jak w artykule Story Ribbons):
  1. tekst → rozdziały i akapity                       (tekst.py, bez modelu)
  2. rozdział → sceny ze szczegółami                   (sceny.py, model)
     pętla: granice scen bez luk i nakładek             (sceny.normalizuj, kod)
     pętla: zmyślone cytaty                             (korekty.py, kod)
     pętla: duplikaty postaci, miejsc i motywów         (korekty.py, model korekt)
  3. streszczenia rozdziałów, postaci, miejsc           (agregacja.py, model)
     pętla: duplikaty grup postaci                      (agregacja.py, model korekt)
  +  typy granic scen, wymiary w języku naturalnym      (statystyki.py, wymiary.py)
  4. plik JSON dla wizualizacji                         (eksport.py)

W trybie `pliki` niezależne zapytania jednej rundy zapisują się razem, więc agent albo
człowiek dostaje komplet pracy naraz, a nie po jednym pliku.
"""

from __future__ import annotations

from collections import Counter

from pydantic import BaseModel, ValidationError

from . import agregacja, eksport, korekty, statystyki, wymiary
from . import modele as M
from .konfiguracja import Konfiguracja
from .llm import BrakOdpowiedzi, Klient, Zapytanie
from .sceny import normalizuj, zapytanie_sceny
from .tekst import wczytaj_rozdzialy

# Przedrostek identyfikatora zapytania → schemat odpowiedzi
SCHEMATY: dict[str, type[BaseModel]] = {
    "sceny-": M.OdpowiedzSceny,
    "duplikaty-": M.OdpowiedzDuplikaty,
    "rozdzialy-": M.OdpowiedzRozdzialy,
    "postacie": M.OdpowiedzPostacie,
    "miejsca": M.OdpowiedzMiejsca,
    "granice": M.OdpowiedzGranice,
    "cecha-": M.OdpowiedzCecha,
    "kategoria-": M.OdpowiedzKategoria,
    "pytanie-": M.OdpowiedzPytanie,
}


def schemat_dla(id_: str) -> type[BaseModel]:
    for przedrostek, model in SCHEMATY.items():
        if id_.startswith(przedrostek):
            return model
    raise KeyError(f"Nieznany rodzaj zapytania: {id_}")


def klient(k: Konfiguracja, tryb: str) -> Klient:
    return Klient(k.katalog_pracy, tryb, k.model, k.model_korekt, k.wysilek, k.rownolegle)


def sprawdz_odpowiedz(k: Konfiguracja, id_: str, katalog: str | None = None) -> tuple[bool, str]:
    """Tylko zgodność ze schematem. Cytatów i granic scen celowo nie sprawdzamy tutaj:
    poprawia je dopiero potok, tak samo w trybie API i w trybie plików."""
    from pathlib import Path
    plik = (Path(katalog) if katalog else k.katalog_pracy / "odpowiedzi") / f"{id_}.json"
    if not plik.exists():
        return False, f"Brak pliku {plik}"
    try:
        schemat_dla(id_).model_validate_json(plik.read_text(encoding="utf-8"))
    except ValidationError as e:
        return False, str(e)
    return True, ""


def oczekujace(k: Konfiguracja) -> list[str]:
    zap = k.katalog_pracy / "zapytania"
    odp = k.katalog_pracy / "odpowiedzi"
    if not zap.exists():
        return []
    return sorted(p.stem for p in zap.glob("*.txt") if not (odp / f"{p.stem}.json").exists())


def runda(*kroki):
    """Uruchamia niezależne kroki; braki odpowiedzi z wszystkich zgłasza naraz."""
    wyniki, braki, katalog = [], [], None
    for krok in kroki:
        try:
            wyniki.append(krok())
        except BrakOdpowiedzi as e:
            braki += e.ids
            katalog = e.katalog
            wyniki.append(None)
    if braki:
        raise BrakOdpowiedzi(braki, katalog)
    return wyniki


# ---------- krok 2 ----------

def krok_sceny(k: Konfiguracja, kl: Klient):
    rozdzialy = wczytaj_rozdzialy(k)
    zapytania = [zapytanie_sceny(k, r) for r in rozdzialy]
    odpowiedzi = kl.wiele(zapytania)
    sceny: list[dict] = []
    sceny_r: dict[str, list[dict]] = {}
    pokrycie = {"scen_przed": 0, "scen_po": 0, "zmienione_granice": 0, "usuniete": 0, "rozdzialy_z_poprawka": 0}
    for r, z in zip(rozdzialy, zapytania):
        lista, p = normalizuj(odpowiedzi[z.id], r)
        for klucz in ("scen_przed", "scen_po", "zmienione_granice", "usuniete"):
            pokrycie[klucz] += getattr(p, klucz)
        pokrycie["rozdzialy_z_poprawka"] += bool(p.opis)
        sceny_r[r.id] = []
        for nr, s in enumerate(lista, start=1):
            d = {
                "id": f"{r.id}-S{nr:02d}", "rozdzial": r.id, "nr": nr,
                "od": s.od_akapitu, "do": s.do_akapitu,
                "znaki": sum(len(a) for a in r.akapity[s.od_akapitu - 1:s.do_akapitu]),
                "tytul": s.tytul, "streszczenie": s.streszczenie, "miejsce": s.miejsce.strip(),
                "powod": s.powod_podzialu, "konflikt": s.konflikt, "waznosc": s.waznosc,
                "nastroj": s.nastroj, "najwazniejsza_dlaczego": s.najwazniejsza_dlaczego,
                "postacie": [p.model_dump() for p in s.postacie if p.nazwa.strip()],
                "motywy": [m.model_dump() for m in s.motywy if m.nazwa.strip()],
            }
            for e in d["postacie"] + d["motywy"]:
                e["nazwa"] = e["nazwa"].strip()
            sceny_r[r.id].append(d)
            sceny.append(d)
    return rozdzialy, sceny, sceny_r, pokrycie


# ---------- całość ----------

def uruchom(k: Konfiguracja, tryb: str) -> dict:
    kl = klient(k, tryb)

    rozdzialy, sceny, sceny_r, pokrycie = krok_sceny(k, kl)
    print(f"Krok 2: {len(sceny)} scen w {len(rozdzialy)} rozdziałach "
          f"(poprawione granice: {pokrycie['zmienione_granice']})")

    cytaty = korekty.zweryfikuj_cytaty(rozdzialy, sceny_r)
    zle = sum(n for (_, s), n in cytaty.items() if s in ("zmieniony", "zmyslony"))
    print(f"Pętla cytatów: {zle} cytatów bez pokrycia w tekście zastąpionych wyjaśnieniem")

    mapy, duplikaty = korekty.grupuj_duplikaty(k, kl, sceny)
    scalenia = korekty.zastosuj_mapy(sceny, mapy)
    print("Pętla duplikatów: " + ", ".join(
        f"{r} {d['nazw_przed']} → {d['nazw_po']}" for r, d in duplikaty.items()))

    tomy = [t.id for t in k.tomy]
    stresz_r, opisy_p, opisy_m, granice, *cechy_wyniki = runda(
        lambda: agregacja.streszczenia_rozdzialow(k, kl, rozdzialy, sceny_r),
        lambda: agregacja.opisy_postaci(k, kl, sceny),
        lambda: agregacja.opisy_miejsc(k, kl, sceny),
        lambda: statystyki.typy_granic(k, kl, sceny),
        *[(lambda c=c: wymiary.policz_ceche(k, kl, c, sceny, tomy)) for c in k.cechy],
    )
    print("Krok 3: streszczenia rozdziałów, postaci i miejsc gotowe")

    spis = [{"id": r.id, "tytul": r.tytul, "streszczenie": stresz_r[r.id]["streszczenie"],
             "sceny": [(s["id"], s["tytul"], s["streszczenie"]) for s in sceny_r[r.id]]} for r in rozdzialy]
    nk = len(k.kategorie)
    grupy, *reszta = runda(
        lambda: agregacja.scal_grupy(k, kl, opisy_p),
        *[(lambda c=c: wymiary.policz_kategorie(k, kl, c, opisy_p, sceny)) for c in k.kategorie],
        *[(lambda q=q: odpowiedz_na_pytanie(k, kl, q, spis)) for q in k.pytania],
    )
    kategorie_wyniki, pytania = reszta[:nk], reszta[nk:]
    for s in sceny:
        s["granica"] = granice.get(s["id"])

    st = statystyki.policz(rozdzialy, sceny, cytaty, granice, pokrycie, duplikaty, grupy, scalenia)
    cechy = [{"nazwa": c.nazwa, "opis": c.opis, "wyniki": w} for c, w in zip(k.cechy, cechy_wyniki)]
    kategorie = [{"nazwa": c.nazwa, "opis": c.opis, **w} for c, w in zip(k.kategorie, kategorie_wyniki)]
    wynik = eksport.zapisz(k, rozdzialy, sceny, stresz_r, opisy_p, opisy_m, mapy, cechy, kategorie, st, tryb,
                           [p for p in pytania if p])
    print(f"Krok 4: {k.plik_wynikowy} ({len(wynik['postacie'])} postaci, "
          f"{len(wynik['miejsca'])} miejsc, {len(wynik['motywy'])} motywów)")
    cp, cm = st["cytaty_postaci"], st["cytaty_motywow"]
    print(f"Trafność cytatów: postacie {cp['trafnosc']}, motywy {cm['trafnosc']}")
    return wynik


# ---------- „Zapytaj model” ----------

def zapytanie_pytania(k: Konfiguracja, pytanie: str, spis: list[dict]) -> Zapytanie:
    import hashlib

    from . import prompty
    linie = []
    for r in spis:
        linie.append(f"## {r['id']} „{r['tytul']}”: {r['streszczenie']}")
        linie += [f"- {sid} „{t}”: {st}" for sid, t, st in r["sceny"]]
    tresc = f"Książka: {k.autor}, „{k.tytul}”\n\n" + "\n".join(linie) + f"\n\nPytanie czytelnika: {pytanie}"
    id_ = "pytanie-" + hashlib.md5(pytanie.encode("utf-8")).hexdigest()[:10]
    return Zapytanie(id_, prompty.PYTANIE, tresc, M.OdpowiedzPytanie, max_tokens=4000)


def odpowiedz_na_pytanie(k: Konfiguracja, kl: Klient, pytanie: str, spis: list[dict]) -> dict | None:
    o = kl.jedno(zapytanie_pytania(k, pytanie, spis))
    sceny = {sid: r["id"] for r in spis for sid, _, _ in r["sceny"]}
    if o.scena not in sceny:
        return None  # model wskazał nieistniejącą scenę: pytania nie pokazujemy
    return {"pytanie": pytanie, "rozdzial": sceny[o.scena], "scena": o.scena, "odpowiedz": o.odpowiedz}


def pytaj(k: Konfiguracja, tryb: str, pytanie: str) -> dict:
    """Pytanie z wiersza poleceń, na podstawie gotowego pliku danych wizualizacji."""
    import json

    dane = json.loads(k.plik_wynikowy.read_text(encoding="utf-8"))
    sceny = {s["id"]: s for s in dane["sceny"]}
    spis = [{"id": r["id"], "tytul": r["tytul"], "streszczenie": r["streszczenie"],
             "sceny": [(sid, sceny[sid]["tytul"], sceny[sid]["streszczenie"]) for sid in r["sceny"]]}
            for r in dane["rozdzialy"]]
    wynik = odpowiedz_na_pytanie(k, klient(k, tryb), pytanie, spis)
    return wynik or {"pytanie": pytanie, "blad": "model wskazał scenę, której nie ma w danych"}
