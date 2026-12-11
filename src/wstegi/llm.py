"""Warstwa modelu językowego: jedno miejsce, w którym potok pyta model.

Dwa tryby, ten sam katalog odpowiedzi:

* `api` — zapytanie idzie do Claude API (Anthropic SDK, structured outputs, streaming).
* `pliki` — zapytanie trafia do `praca/<książka>/zapytania/<id>.txt`, a potok czeka na plik
  `praca/<książka>/odpowiedzi/<id>.json`. Odpowiedź może przygotować agent (np. Claude Code)
  albo człowiek z czatem. Przydaje się, gdy nie masz klucza API.

W obu trybach odpowiedź zapisana na dysku jest pamięcią podręczną: ponowne uruchomienie
potoku nie pyta modelu drugi raz, więc kolejne kroki da się poprawiać bez kosztów.
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ValidationError

from .modele import schemat


@dataclass
class Zapytanie:
    id: str
    system: str
    tresc: str
    model: type[BaseModel]
    max_tokens: int = 32000
    korekta: bool = False  # True: pętla korekcyjna, idzie do modelu korekt


class BrakOdpowiedzi(Exception):
    """W trybie `pliki`: część zapytań czeka na odpowiedź."""

    def __init__(self, ids: list[str], katalog: Path):
        self.ids = ids
        self.katalog = katalog
        super().__init__(f"{len(ids)} zapytań czeka na odpowiedź w {katalog}")


class BladOdpowiedzi(Exception):
    pass


class Klient:
    def __init__(self, katalog_pracy: Path, tryb: str, model: str, model_korekt: str,
                 wysilek: str = "medium", rownolegle: int = 4):
        if tryb not in ("api", "pliki"):
            raise ValueError(f"Nieznany tryb {tryb}")
        self.tryb = tryb
        self.model = model
        self.model_korekt = model_korekt
        self.wysilek = wysilek
        self.rownolegle = rownolegle
        self.zapytania = katalog_pracy / "zapytania"
        self.odpowiedzi = katalog_pracy / "odpowiedzi"
        self.koszty = katalog_pracy / "zuzycie.jsonl"
        self.zapytania.mkdir(parents=True, exist_ok=True)
        self.odpowiedzi.mkdir(parents=True, exist_ok=True)
        self._api = None

    # ---------- wspólne ----------

    def plik_odpowiedzi(self, id_: str) -> Path:
        return self.odpowiedzi / f"{id_}.json"

    def wczytaj(self, z: Zapytanie) -> BaseModel | None:
        p = self.plik_odpowiedzi(z.id)
        if not p.exists():
            return None
        try:
            return z.model.model_validate_json(p.read_text(encoding="utf-8"))
        except ValidationError as e:
            raise BladOdpowiedzi(f"Odpowiedź {p} nie pasuje do schematu {z.model.__name__}:\n{e}") from e

    def wiele(self, zapytania: list[Zapytanie]) -> dict[str, BaseModel]:
        """Odpowiedzi na listę zapytań. W trybie `pliki` zbiera wszystkie brakujące naraz."""
        wyniki: dict[str, BaseModel] = {}
        brakujace: list[Zapytanie] = []
        for z in zapytania:
            o = self.wczytaj(z)
            if o is None:
                brakujace.append(z)
            else:
                wyniki[z.id] = o
        if not brakujace:
            return wyniki
        if self.tryb == "pliki":
            for z in brakujace:
                self._zapisz_zapytanie(z)
            raise BrakOdpowiedzi([z.id for z in brakujace], self.zapytania)
        with ThreadPoolExecutor(max_workers=self.rownolegle) as pula:
            for id_, o in zip([z.id for z in brakujace], pula.map(self._zapytaj_api, brakujace)):
                wyniki[id_] = o
        return wyniki

    def jedno(self, z: Zapytanie) -> BaseModel:
        return self.wiele([z])[z.id]

    # ---------- tryb `pliki` ----------

    def _zapisz_zapytanie(self, z: Zapytanie) -> None:
        """Zapytanie w czytelnym pliku tekstowym: instrukcja, schemat, treść."""
        tekst = (
            f"# Zapytanie {z.id}\n\n"
            f"Odpowiedź zapisz jako JSON (UTF-8, sam obiekt, bez komentarzy) w pliku:\n"
            f"{self.plik_odpowiedzi(z.id)}\n"
            f"Sprawdzenie: uv run python -m wstegi sprawdz <książka> {z.id}\n\n"
            f"## Instrukcja (system)\n\n{z.system}\n\n"
            f"## Schemat odpowiedzi ({z.model.__name__})\n\n"
            f"{json.dumps(schemat(z.model), ensure_ascii=False, indent=1)}\n\n"
            f"## Treść zapytania\n\n{z.tresc}\n"
        )
        (self.zapytania / f"{z.id}.txt").write_text(tekst, encoding="utf-8")

    # ---------- tryb `api` ----------

    def _klient_api(self):
        if self._api is None:
            import anthropic  # import tutaj: tryb `pliki` działa bez SDK i bez klucza

            # Poświadczenia: ANTHROPIC_API_KEY albo profil z `ant auth login`.
            self._api = anthropic.Anthropic(max_retries=4)
        return self._api

    def _zapytaj_api(self, z: Zapytanie) -> BaseModel:
        import anthropic

        model = self.model_korekt if z.korekta else self.model
        klient = self._klient_api()
        start = time.time()
        try:
            # Streaming, bo rozdział to dziesiątki tysięcy tokenów wejścia, a odpowiedź
            # bywa długa. `fallbacks="default"`: gdy filtr bezpieczeństwa odmówi
            # (np. przy scenach przemocy), serwer powtórzy zapytanie na modelu zapasowym.
            with klient.beta.messages.stream(
                model=model,
                max_tokens=z.max_tokens,
                system=z.system,
                messages=[{"role": "user", "content": z.tresc}],
                output_config={
                    "effort": self.wysilek,
                    "format": {"type": "json_schema", "schema": schemat(z.model)},
                },
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ) as stream:
                odp = stream.get_final_message()
        except anthropic.AuthenticationError as e:
            raise SystemExit(
                "Brak poświadczeń do Claude API. Zaloguj się (`ant auth login`) albo ustaw "
                "ANTHROPIC_API_KEY. Bez klucza użyj trybu --llm pliki."
            ) from e
        except anthropic.RateLimitError as e:
            raise BladOdpowiedzi(f"{z.id}: limit zapytań wyczerpany mimo ponowień ({e.message})") from e
        except anthropic.APIStatusError as e:
            raise BladOdpowiedzi(f"{z.id}: błąd API {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise BladOdpowiedzi(f"{z.id}: brak połączenia z API") from e

        if odp.stop_reason == "refusal":
            raise BladOdpowiedzi(f"{z.id}: model odmówił odpowiedzi ({odp.stop_details})")
        if odp.stop_reason == "max_tokens":
            raise BladOdpowiedzi(f"{z.id}: odpowiedź ucięta na limicie {z.max_tokens} tokenów")
        tekst = next(b.text for b in odp.content if b.type == "text")
        obiekt = z.model.model_validate_json(tekst)
        self.plik_odpowiedzi(z.id).write_text(
            json.dumps(obiekt.model_dump(), ensure_ascii=False, indent=1), encoding="utf-8"
        )
        with self.koszty.open("a", encoding="utf-8") as f:
            f.write(json.dumps({
                "id": z.id, "model": odp.model, "wejscie": odp.usage.input_tokens,
                "wyjscie": odp.usage.output_tokens, "sekundy": round(time.time() - start, 1),
            }) + "\n")
        return obiekt
