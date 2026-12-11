"""Wczytanie konfiguracji książki (ksiazki/<id>.toml) i ścieżek roboczych."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

KORZEN = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Tom:
    id: str
    nazwa: str
    url: str
    rozdzialow: int


@dataclass(frozen=True)
class Wymiar:
    nazwa: str
    opis: str


@dataclass(frozen=True)
class Konfiguracja:
    id: str
    tytul: str
    autor: str
    rok: int
    zrodlo: str
    zrodlo_url: str
    licencja: str
    tomy: list[Tom]
    naglowek_rozdzialu: str
    koniec_tekstu: str
    model: str
    model_korekt: str
    wysilek: str
    rownolegle: int
    cechy: list[Wymiar] = field(default_factory=list)
    kategorie: list[Wymiar] = field(default_factory=list)
    pytania: list[str] = field(default_factory=list)

    # Ścieżki
    @property
    def katalog_zrodel(self) -> Path:
        return KORZEN / "dane" / "zrodla" / self.id

    @property
    def katalog_pracy(self) -> Path:
        return KORZEN / "praca" / self.id

    @property
    def plik_wynikowy(self) -> Path:
        return KORZEN / "wizualizacja" / "dane" / f"{self.id}.json"

    @property
    def katalog_tekstu(self) -> Path:
        """Tekst rozdziałów dla widoku „Tekst rozdziału”, ładowany przez wizualizację na żądanie."""
        return KORZEN / "wizualizacja" / "dane" / self.id


def wczytaj(id_ksiazki: str) -> Konfiguracja:
    plik = KORZEN / "ksiazki" / f"{id_ksiazki}.toml"
    if not plik.exists():
        raise SystemExit(f"Brak konfiguracji {plik}")
    d = tomllib.loads(plik.read_text(encoding="utf-8"))
    k = d["ksiazka"]
    w = d.get("wymiary", {})
    return Konfiguracja(
        id=k["id"],
        tytul=k["tytul"],
        autor=k["autor"],
        rok=k["rok"],
        zrodlo=k["zrodlo"],
        zrodlo_url=k["zrodlo_url"],
        licencja=k["licencja"],
        tomy=[Tom(**t) for t in d["tomy"]],
        naglowek_rozdzialu=d["podzial"]["naglowek_rozdzialu"],
        koniec_tekstu=d["podzial"]["koniec_tekstu"],
        model=d["llm"]["model"],
        model_korekt=d["llm"]["model_korekt"],
        wysilek=d["llm"]["wysilek"],
        rownolegle=d["llm"].get("rownolegle", 4),
        cechy=[Wymiar(**c) for c in w.get("cechy", [])],
        kategorie=[Wymiar(**c) for c in w.get("kategorie", [])],
        pytania=[q["tresc"] for q in d.get("pytania", [])],
    )
