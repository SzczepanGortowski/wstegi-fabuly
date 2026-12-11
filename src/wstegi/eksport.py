"""Krok 4: jeden plik JSON dla wizualizacji i tekst rozdziałów ładowany na żądanie."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date


def _r(x: float, n: int = 2) -> float:
    return round(float(x), n)


def zapisz(k, rozdzialy, sceny: list[dict], stresz_r: dict, opisy_p: dict, opisy_m: dict,
           mapy: dict, cechy: list[dict], kategorie: list[dict], statystyki: dict, tryb: str,
           pytania: list[dict] | None = None) -> dict:
    # Postacie: od najczęstszej. Miejsca: w kolejności pierwszego pojawienia się (jak w Story Ribbons).
    licz_p: dict[str, int] = defaultdict(int)
    rozdz_p: dict[str, set] = defaultdict(set)
    pierwsza_p: dict[str, int] = {}
    pierwsze_m: dict[str, int] = {}
    licz_m: dict[str, int] = defaultdict(int)
    licz_t: dict[str, int] = defaultdict(int)
    for i, s in enumerate(sceny):
        pierwsze_m.setdefault(s["miejsce"], i)
        licz_m[s["miejsce"]] += 1
        for p in s["postacie"]:
            licz_p[p["nazwa"]] += 1
            rozdz_p[p["nazwa"]].add(s["rozdzial"])
            pierwsza_p.setdefault(p["nazwa"], i)
        for m in s["motywy"]:
            licz_t[m["nazwa"]] += 1
    postacie = sorted(licz_p, key=lambda n: (-licz_p[n], pierwsza_p[n]))
    miejsca = sorted(licz_m, key=lambda n: pierwsze_m[n])
    motywy = sorted(licz_t, key=lambda n: -licz_t[n])
    ip = {n: i for i, n in enumerate(postacie)}
    im = {n: i for i, n in enumerate(miejsca)}
    it = {n: i for i, n in enumerate(motywy)}

    def warianty(rodzaj: str, nazwa: str) -> list[str]:
        return sorted(w for w, kan in mapy[rodzaj].items() if kan == nazwa and w != nazwa)

    grupy_kolejnosc: list[str] = []
    for n in postacie:
        g = opisy_p[n]["grupa"]
        if g not in grupy_kolejnosc:
            grupy_kolejnosc.append(g)

    sceny_r: dict[str, list[dict]] = defaultdict(list)
    for s in sceny:
        sceny_r[s["rozdzial"]].append(s)

    wynik = {
        "meta": {
            "tytul": k.tytul, "autor": k.autor, "rok": k.rok, "zrodlo": k.zrodlo,
            "zrodlo_url": k.zrodlo_url, "licencja": k.licencja, "model": k.model,
            "model_korekt": k.model_korekt, "tryb": tryb, "wygenerowano": date.today().isoformat(),
            "pochodzenie": _pochodzenie(k),
        },
        "rozdzialy": [],
        "sceny": [],
        "postacie": [],
        "miejsca": [],
        "motywy": [],
        "grupy": grupy_kolejnosc,
        "cechy": [],
        "kategorie": [],
        "statystyki": statystyki,
        "pytania": pytania or [],
    }
    for r in rozdzialy:
        ss = sceny_r[r.id]
        znaki = [s["znaki"] for s in ss]
        nastroj = sum(s["nastroj"] * z for s, z in zip(ss, znaki)) / max(1, sum(znaki))
        st_r = stresz_r[r.id]
        wynik["rozdzialy"].append({
            "id": r.id, "tom": r.tom, "tomNazwa": r.tom_nazwa, "nr": r.numer, "rzym": r.rzymski,
            "tytul": r.tytul, "akapity": len(r.akapity), "znaki": sum(len(a) for a in r.akapity),
            "streszczenie": st_r["streszczenie"], "waznosc": _r(st_r["waznosc"]),
            "konflikt": _r(st_r["konflikt"]), "nastroj": _r(nastroj),
            "sceny": [s["id"] for s in ss],
            "relacje": [{"a": ip[x["postac_a"]], "b": ip[x["postac_b"]], "opis": x["opis"]}
                        for x in st_r["relacje"] if x["postac_a"] in ip and x["postac_b"] in ip],
        })
    for s in sceny:
        wynik["sceny"].append({
            "id": s["id"], "r": s["rozdzial"], "nr": s["nr"], "od": s["od"], "do": s["do"],
            "znaki": s["znaki"], "tytul": s["tytul"], "streszczenie": s["streszczenie"],
            "miejsce": im[s["miejsce"]], "miejsceOryg": s["miejsce_oryg"], "powod": s["powod"],
            "granica": s.get("granica"), "konflikt": _r(s["konflikt"]), "waznosc": _r(s["waznosc"]),
            "nastroj": _r(s["nastroj"]), "glownaDlaczego": s["najwazniejsza_dlaczego"],
            "postacie": [{"p": ip[p["nazwa"]], "w": _r(p["waznosc"]), "n": _r(p["nastroj"]),
                          "e": p["emocje"], "c": p["cytat"], "x": p["wyjasnienie"]} for p in s["postacie"]],
            "motywy": [{"m": it[m["nazwa"]], "w": _r(m["waznosc"]), "c": m["cytat"], "x": m["wyjasnienie"]}
                       for m in s["motywy"]],
        })
    for n in postacie:
        o = opisy_p[n]
        wynik["postacie"].append({
            "nazwa": n, "warianty": warianty("postacie", n), "grupa": o["grupa"], "kolor": o["kolor"],
            "kolorDlaczego": o["kolor_dlaczego"], "opis": o["opis"], "cytat": o["cytat"],
            "sceny": licz_p[n], "rozdzialy": len(rozdz_p[n]), "pierwsza": pierwsza_p[n],
        })
    for n in miejsca:
        o = opisy_m.get(n, {"opis": "", "cytat": None})
        wynik["miejsca"].append({"nazwa": n, "warianty": warianty("miejsca", n), "opis": o["opis"],
                                 "cytat": o["cytat"], "sceny": licz_m[n], "pierwsza": pierwsze_m[n]})
    for n in motywy:
        wynik["motywy"].append({"nazwa": n, "warianty": warianty("motywy", n), "sceny": licz_t[n]})
    for c in cechy:
        wynik["cechy"].append({
            "nazwa": c["nazwa"], "opis": c["opis"],
            "wyniki": {sid: {str(ip[p]): v for p, v in w.items() if p in ip} for sid, w in c["wyniki"].items()},
        })
    for kat in kategorie:
        wynik["kategorie"].append({
            "nazwa": kat["nazwa"], "opis": kat["opis"], "wartosci": kat["wartosci"],
            "porzadkowa": kat["porzadkowa"],
            "przypisania": {str(ip[p]): {"w": v["wartosc"], "d": v["dlaczego"]}
                            for p, v in kat["przypisania"].items() if p in ip},
        })

    k.plik_wynikowy.parent.mkdir(parents=True, exist_ok=True)
    k.plik_wynikowy.write_text(json.dumps(wynik, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    k.katalog_tekstu.mkdir(parents=True, exist_ok=True)
    for r in rozdzialy:
        (k.katalog_tekstu / f"{r.id}.json").write_text(
            json.dumps({"id": r.id, "akapity": r.akapity}, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8")
    (k.katalog_pracy / "statystyki.json").write_text(
        json.dumps(statystyki, ensure_ascii=False, indent=1), encoding="utf-8")
    slownik_en(k)
    return wynik


def slownik_en(k) -> None:
    """Słownik wersji angielskiej (ksiazki/<id>.en.json) obok danych wykresu, jeśli istnieje."""
    import shutil
    from .konfiguracja import KORZEN

    zrodlo = KORZEN / "ksiazki" / f"{k.id}.en.json"
    if zrodlo.exists():
        shutil.copy2(zrodlo, k.plik_wynikowy.with_name(f"{k.id}.en.json"))


def _pochodzenie(k) -> str:
    p = k.katalog_pracy / "pochodzenie.txt"
    return p.read_text(encoding="utf-8").strip() if p.exists() else ""


def na_strone(k, cel: str, kanoniczny: str | None = None) -> int:
    """Kopia wizualizacji z danymi jednej książki do katalogu strony statycznej."""
    import shutil
    from pathlib import Path

    zrodlo = k.plik_wynikowy.parent.parent
    docel = Path(cel)
    (docel / "dane" / k.id).mkdir(parents=True, exist_ok=True)
    html = (zrodlo / "index.html").read_text(encoding="utf-8")
    if kanoniczny:
        html = html.replace("<title>", f'<link rel="canonical" href="{kanoniczny}">\n<title>', 1)
    (docel / "index.html").write_text(html, encoding="utf-8")
    n = 1
    for nazwa in ("wstegi.js", "wstegi.css"):
        shutil.copy2(zrodlo / nazwa, docel / nazwa)
        n += 1
    shutil.copy2(k.plik_wynikowy, docel / "dane" / k.plik_wynikowy.name)
    n += 1
    slownik = k.plik_wynikowy.with_name(f"{k.id}.en.json")
    if slownik.exists():
        shutil.copy2(slownik, docel / "dane" / slownik.name)
        n += 1
    for p in sorted(k.katalog_tekstu.glob("*.json")):
        shutil.copy2(p, docel / "dane" / k.id / p.name)
        n += 1
    return n
