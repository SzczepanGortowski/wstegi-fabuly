"""Krok 1: pobranie tekstu i podział na rozdziały oraz akapity.

To jedyny krok bez modelu językowego. Autorzy Story Ribbons próbowali zlecić go modelowi,
ale ten gubił rozdziały i mylił interpunkcję w nagłówkach. Wzorzec + ręcznie wpisana
liczba rozdziałów w konfiguracji są pewniejsze.
"""

from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

from .konfiguracja import Konfiguracja

RZYMSKIE = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def z_rzymskiej(s: str) -> int:
    wynik = 0
    for i, z in enumerate(s):
        w = RZYMSKIE[z]
        if i + 1 < len(s) and RZYMSKIE[s[i + 1]] > w:
            wynik -= w
        else:
            wynik += w
    return wynik


@dataclass
class Rozdzial:
    id: str  # np. "T1-03"
    tom: str  # "T1"
    tom_nazwa: str  # "Tom I"
    numer: int  # 3
    rzymski: str  # "III"
    tytul: str
    akapity: list[str]

    @property
    def nazwa(self) -> str:
        return f"{self.tom_nazwa}, rozdział {self.rzymski}: „{self.tytul}”"


def pobierz(k: Konfiguracja) -> list[Path]:
    """Pobiera pliki TXT tomów, jeśli jeszcze ich nie ma."""
    k.katalog_zrodel.mkdir(parents=True, exist_ok=True)
    pliki = []
    for t in k.tomy:
        cel = k.katalog_zrodel / f"{t.id}.txt"
        if not cel.exists():
            print(f"Pobieram {t.url}")
            with urllib.request.urlopen(t.url, timeout=60) as r:
                cel.write_bytes(r.read())
        pliki.append(cel)
    return pliki


def oczysc_akapit(s: str) -> str:
    # Wolne Lektury zaznaczają kursywę gwiazdkami (*Tek*). Dla analizy nie są potrzebne,
    # a przeszkadzałyby w dosłownym porównaniu cytatów.
    s = s.replace("*", "")
    return re.sub(r"\s+", " ", s).strip()


def podziel_tom(tekst: str, tom_id: str, tom_nazwa: str, naglowek: str, koniec: str) -> list[Rozdzial]:
    wiersze = tekst.replace("\r\n", "\n").split("\n")
    wz_nagl = re.compile(naglowek)
    wz_konca = re.compile(koniec)
    rozdzialy: list[Rozdzial] = []
    biezacy: Rozdzial | None = None
    for w in wiersze:
        if wz_konca.match(w.strip()):
            break
        m = wz_nagl.match(w.strip())
        if m:
            rzym, tytul = m.group(1), m.group(2).strip()
            nr = z_rzymskiej(rzym)
            biezacy = Rozdzial(
                id=f"{tom_id}-{nr:02d}", tom=tom_id, tom_nazwa=tom_nazwa,
                numer=nr, rzymski=rzym, tytul=tytul, akapity=[],
            )
            rozdzialy.append(biezacy)
            continue
        if biezacy is not None and w.strip():
            biezacy.akapity.append(oczysc_akapit(w))
    return rozdzialy


def podziel(k: Konfiguracja) -> list[Rozdzial]:
    pliki = pobierz(k)
    wszystkie: list[Rozdzial] = []
    for t, plik in zip(k.tomy, pliki):
        r = podziel_tom(plik.read_text(encoding="utf-8"), t.id, t.nazwa, k.naglowek_rozdzialu, k.koniec_tekstu)
        numery = [x.numer for x in r]
        if len(r) != t.rozdzialow or numery != list(range(1, t.rozdzialow + 1)):
            raise SystemExit(
                f"{t.nazwa}: znalazłem {len(r)} rozdziałów ({numery}), a konfiguracja mówi {t.rozdzialow}. "
                "Popraw wzorzec nagłówka albo liczbę w pliku TOML."
            )
        wszystkie.extend(r)
    k.katalog_pracy.mkdir(parents=True, exist_ok=True)
    (k.katalog_pracy / "rozdzialy.json").write_text(
        json.dumps([asdict(r) for r in wszystkie], ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return wszystkie


def wczytaj_rozdzialy(k: Konfiguracja) -> list[Rozdzial]:
    plik = k.katalog_pracy / "rozdzialy.json"
    if not plik.exists():
        return podziel(k)
    return [Rozdzial(**d) for d in json.loads(plik.read_text(encoding="utf-8"))]


def ponumerowany(r: Rozdzial) -> str:
    """Tekst rozdziału z numerami akapitów, tak jak widzi go model."""
    return "\n".join(f"[{i}] {a}" for i, a in enumerate(r.akapity, start=1))
