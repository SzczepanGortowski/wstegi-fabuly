"""Schematy odpowiedzi modelu językowego.

Każde zapytanie ma swój schemat. Z modelu pydantic powstaje schemat JSON wysyłany jako
`output_config.format` (structured outputs), więc odpowiedź API zawsze ma właściwą
strukturę. Zakresów liczb schemat nie wymusza: pilnuje ich `przytnij()` przy wczytaniu.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------- Krok 2: sceny w rozdziale ----------

class PostacWScenie(Model):
    nazwa: str
    waznosc: float
    nastroj: float
    emocje: str
    cytat: str
    wyjasnienie: str


class MotywWScenie(Model):
    nazwa: str
    waznosc: float
    cytat: str
    wyjasnienie: str


class Scena(Model):
    od_akapitu: int
    do_akapitu: int
    tytul: str
    streszczenie: str
    miejsce: str
    powod_podzialu: str
    konflikt: float
    waznosc: float
    nastroj: float
    postacie: list[PostacWScenie]
    najwazniejsza_dlaczego: str
    motywy: list[MotywWScenie]


class OdpowiedzSceny(Model):
    sceny: list[Scena]


# ---------- Pętla korekcyjna: duplikaty postaci, miejsc i motywów ----------

class GrupaNazw(Model):
    nazwa: str  # nazwa kanoniczna
    warianty: list[str]  # wszystkie nazwy z wejścia, które oznaczają to samo


class OdpowiedzDuplikaty(Model):
    grupy: list[GrupaNazw]


# ---------- Krok 3: streszczenia ----------

class Relacja(Model):
    postac_a: str
    postac_b: str
    opis: str


class StreszczenieRozdzialu(Model):
    rozdzial: str  # id rozdziału, np. "T1-03"
    streszczenie: str
    waznosc: float
    konflikt: float
    relacje: list[Relacja]


class OdpowiedzRozdzialy(Model):
    rozdzialy: list[StreszczenieRozdzialu]


class OpisPostaci(Model):
    postac: str
    grupa: str
    opis: str
    kolor: str  # #rrggbb
    kolor_dlaczego: str
    cytat_nr: int  # numer cytatu z listy kandydatów (od 1), 0 = żaden


class OdpowiedzPostacie(Model):
    postacie: list[OpisPostaci]


class OpisMiejsca(Model):
    miejsce: str
    opis: str
    cytat_nr: int


class OdpowiedzMiejsca(Model):
    miejsca: list[OpisMiejsca]


# ---------- Ocena: typy granic scen ----------

class TypGranicy(Model):
    scena: str
    typ: str  # jedna z wartości TYPY_GRANIC


class OdpowiedzGranice(Model):
    granice: list[TypGranicy]


TYPY_GRANIC = ["zmiana miejsca", "zmiana postaci", "zmiana czasu", "przesunięcie uwagi", "działanie postaci"]


# ---------- Wymiary w języku naturalnym ----------

class WynikPostaci(Model):
    postac: str
    wynik: float  # 0..1


class WynikSceny(Model):
    scena: str
    postacie: list[WynikPostaci]


class OdpowiedzCecha(Model):
    sceny: list[WynikSceny]


class PrzypisanieKategorii(Model):
    postac: str
    wartosc: str
    dlaczego: str


class OdpowiedzKategoria(Model):
    wartosci: list[str]  # w kolejności, w jakiej mają stać w legendzie
    porzadkowa: bool  # czy wartości tworzą skalę (np. niska → wysoka)
    postacie: list[PrzypisanieKategorii]


# ---------- Pytanie do modelu („Zapytaj model”) ----------

class OdpowiedzPytanie(Model):
    rozdzial: str
    scena: str
    odpowiedz: str


def schemat(model: type[BaseModel]) -> dict:
    """Schemat JSON bez `$ref` i tytułów: najprostsza postać dla structured outputs."""
    surowy = model.model_json_schema()
    definicje = surowy.pop("$defs", {})

    def rozwin(x):
        if isinstance(x, dict):
            if "$ref" in x:
                return rozwin(definicje[x["$ref"].split("/")[-1]])
            return {k: rozwin(v) for k, v in x.items() if k not in ("title", "description")}
        if isinstance(x, list):
            return [rozwin(v) for v in x]
        return x

    return rozwin(surowy)


def przytnij(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(x)))
