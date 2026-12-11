"""Krok 2: podział rozdziałów na sceny i szczegóły scen (dekompozycja)."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import prompty
from .konfiguracja import Konfiguracja
from .llm import Zapytanie
from .modele import OdpowiedzSceny, Scena, przytnij
from .tekst import Rozdzial, ponumerowany


def zapytanie_sceny(k: Konfiguracja, r: Rozdzial) -> Zapytanie:
    tresc = (
        f"Książka: {k.autor}, „{k.tytul}” ({k.rok})\n"
        f"{r.nazwa}\n"
        f"Liczba akapitów: {len(r.akapity)}\n\n"
        f"{ponumerowany(r)}"
    )
    return Zapytanie(id=f"sceny-{r.id}", system=prompty.SCENY, tresc=tresc, model=OdpowiedzSceny,
                     max_tokens=48000)


@dataclass
class PoprawkiPokrycia:
    """Ślad deterministycznej korekty granic scen (luki, nakładki, kolejność)."""
    scen_przed: int = 0
    scen_po: int = 0
    zmienione_granice: int = 0
    usuniete: int = 0
    opis: list[str] = field(default_factory=list)


def normalizuj(odp: OdpowiedzSceny, r: Rozdzial) -> tuple[list[Scena], PoprawkiPokrycia]:
    """Sceny pokrywają akapity 1..N bez luk i nakładek; liczby w zakresach.

    Za granice uznajemy początki scen podane przez model: koniec sceny to akapit przed
    początkiem następnej. To ta sama decyzja niezależnie od trybu (API czy pliki).
    """
    n = len(r.akapity)
    p = PoprawkiPokrycia(scen_przed=len(odp.sceny))
    sceny = sorted(odp.sceny, key=lambda s: (s.od_akapitu, s.do_akapitu))
    widziane: set[int] = set()
    wynik: list[Scena] = []
    for s in sceny:
        od = s.od_akapitu
        if od > n or od in widziane:
            p.usuniete += 1
            p.opis.append(f"usunięta scena od akapitu {od}")
            continue
        widziane.add(od)
        wynik.append(s.model_copy(deep=True))
    if not wynik:
        raise ValueError(f"{r.id}: model nie zwrócił żadnej poprawnej sceny")
    if wynik[0].od_akapitu != 1:
        p.opis.append(f"pierwsza scena zaczynała się od {wynik[0].od_akapitu}")
        wynik[0].od_akapitu = 1
    for i, s in enumerate(wynik):
        koniec = wynik[i + 1].od_akapitu - 1 if i + 1 < len(wynik) else n
        if s.do_akapitu != koniec:
            p.zmienione_granice += 1
            p.opis.append(f"scena {s.od_akapitu}: koniec {s.do_akapitu} → {koniec}")
            s.do_akapitu = koniec
        s.konflikt = przytnij(s.konflikt, 0, 1)
        s.waznosc = przytnij(s.waznosc, 0, 1)
        s.nastroj = przytnij(s.nastroj, -1, 1)
        for c in s.postacie:
            c.waznosc = przytnij(c.waznosc, 0, 1)
            c.nastroj = przytnij(c.nastroj, -1, 1)
        for m in s.motywy:
            m.waznosc = przytnij(m.waznosc, 0, 1)
    p.scen_po = len(wynik)
    return wynik, p
