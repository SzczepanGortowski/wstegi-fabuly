"""Wiersz poleceń: `python -m wstegi <polecenie> <książka> ...`."""

from __future__ import annotations

import argparse
import http.server
import json
import functools
import sys

from pydantic import ValidationError

from . import potok
from .konfiguracja import KORZEN, wczytaj
from .llm import BrakOdpowiedzi, BladOdpowiedzi


def main(argv: list[str] | None = None) -> int:
    for strumien in (sys.stdout, sys.stderr):
        if hasattr(strumien, "reconfigure"):
            strumien.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(prog="wstegi", description="Wstęgi fabuły: potok LLM i wizualizacja")
    sub = ap.add_subparsers(dest="polecenie", required=True)

    p = sub.add_parser("przygotuj", help="krok 1: pobierz tekst i podziel na rozdziały")
    p.add_argument("ksiazka")

    p = sub.add_parser("uruchom", help="cały potok: kroki 2–4, wymiary i statystyki")
    p.add_argument("ksiazka")
    p.add_argument("--llm", choices=["api", "pliki"], default="api",
                   help="api: Claude API; pliki: zapytania do plików, odpowiedzi od agenta lub człowieka")

    p = sub.add_parser("sprawdz", help="sprawdź plik odpowiedzi względem schematu (tryb pliki)")
    p.add_argument("ksiazka")
    p.add_argument("id", nargs="+")
    p.add_argument("--katalog", help="inny katalog odpowiedzi, np. do porównania modeli")

    p = sub.add_parser("porownaj", help="statystyki scen i cytatów dla odpowiedzi z innego katalogu")
    p.add_argument("ksiazka")
    p.add_argument("katalog", nargs="+", help="katalogi z plikami sceny-*.json")

    p = sub.add_parser("status", help="które zapytania czekają na odpowiedź")
    p.add_argument("ksiazka")

    p = sub.add_parser("pytaj", help="zapytaj model, gdzie w powieści szukać odpowiedzi")
    p.add_argument("ksiazka")
    p.add_argument("pytanie")
    p.add_argument("--llm", choices=["api", "pliki"], default="api")

    p = sub.add_parser("strona", help="skopiuj wizualizację z danymi do katalogu strony WWW")
    p.add_argument("ksiazka")
    p.add_argument("cel", help="katalog docelowy, np. …/public/blog/<slug>/wstegi")
    p.add_argument("--kanoniczny", help="adres wpisu, który osadza wykres (link rel=canonical)")

    p = sub.add_parser("podglad", help="serwer HTTP z wizualizacją na http://localhost:8000")
    p.add_argument("--port", type=int, default=8000)

    a = ap.parse_args(argv)

    if a.polecenie == "podglad":
        katalog = KORZEN / "wizualizacja"
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(katalog))
        print(f"Wizualizacja: http://localhost:{a.port}/  (Ctrl+C kończy)")
        http.server.ThreadingHTTPServer(("127.0.0.1", a.port), handler).serve_forever()
        return 0

    k = wczytaj(a.ksiazka)

    if a.polecenie == "przygotuj":
        from .tekst import podziel
        rozdzialy = podziel(k)
        akapity = sum(len(r.akapity) for r in rozdzialy)
        znaki = sum(len(x) for r in rozdzialy for x in r.akapity)
        print(f"{len(rozdzialy)} rozdziałów, {akapity} akapitów, {znaki:,} znaków".replace(",", " "))
        for r in rozdzialy:
            print(f"  {r.id}  {len(r.akapity):5d} akap.  {r.tytul}")
        return 0

    if a.polecenie == "strona":
        from .eksport import na_strone
        pliki = na_strone(k, a.cel, a.kanoniczny)
        print(f"Skopiowano {pliki} plików do {a.cel}")
        return 0

    if a.polecenie == "sprawdz":
        bledy = 0
        for id_ in a.id:
            ok, opis = potok.sprawdz_odpowiedz(k, id_, a.katalog)
            print(("OK   " if ok else "BŁĄD ") + id_ + ("" if ok else "\n" + opis))
            bledy += not ok
        return 1 if bledy else 0

    if a.polecenie == "porownaj":
        from .porownanie import porownaj
        porownaj(k, a.katalog)
        return 0

    if a.polecenie == "status":
        oczekujace = potok.oczekujace(k)
        print(f"Czeka na odpowiedź: {len(oczekujace)}")
        for id_ in oczekujace:
            print("  " + id_)
        return 0

    try:
        if a.polecenie == "uruchom":
            potok.uruchom(k, a.llm)
        elif a.polecenie == "pytaj":
            print(json.dumps(potok.pytaj(k, a.llm, a.pytanie), ensure_ascii=False, indent=2))
    except BrakOdpowiedzi as e:
        print(f"\nTryb pliki: {len(e.ids)} zapytań czeka na odpowiedź.")
        print(f"Zapytania: {e.katalog}")
        for id_ in e.ids:
            print("  " + id_)
        print("Gdy odpowiedzi będą w katalogu odpowiedzi/, uruchom polecenie ponownie.")
        return 3
    except (BladOdpowiedzi, ValidationError) as e:
        print(f"Błąd odpowiedzi modelu: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
