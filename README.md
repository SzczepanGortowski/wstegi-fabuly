# Wstęgi fabuły

Wykres fabuły powieści (storyline: każda postać to wstęga biegnąca przez rozdziały) zbudowany
na danych, które z tekstu wyciąga model językowy. Pierwsza książka: „Lalka” Bolesława Prusa.

Projekt powtarza dla polskiej powieści pomysł z artykułu
[*Story Ribbons: Reimagining Storyline Visualizations with Large Language Models*](https://arxiv.org/abs/2508.06772)
(C. Yeh, T. Menon, R. S. Arya, H. He, M. Weigel, F. Viégas, M. Wattenberg, Harvard, 2025).
Kod jest napisany od zera; z artykułu pochodzą struktura potoku, pętle korekcyjne, definicja
sceny i miary oceny.

## Co jest w repozytorium

```
ksiazki/lalka.toml        konfiguracja książki: źródła, liczba rozdziałów, model, wymiary, pytania
ksiazki/lalka.en.json     słownik wersji angielskiej wykresu (tytuły rozdziałów, miejsca, grupy, motywy, kategorie, pytania)
src/wstegi/
  tekst.py                krok 1: pobranie z Wolnych Lektur, podział na rozdziały i akapity
  sceny.py                krok 2: zapytanie o sceny, korekta granic scen
  korekty.py              pętle korekcyjne: zmyślone cytaty, duplikaty nazw
  agregacja.py            krok 3: streszczenia rozdziałów, postaci, miejsc; pętla grup postaci
  wymiary.py              wymiary w języku naturalnym: ranking cechy, kategoria do kolorowania
  statystyki.py           ocena: długość scen, trafność cytatów, typy granic scen
  eksport.py              krok 4: plik JSON dla wizualizacji i tekst rozdziałów
  llm.py                  jedno miejsce, w którym potok pyta model (tryb `api` i tryb `pliki`)
  modele.py               schematy odpowiedzi (pydantic → JSON Schema dla structured outputs)
  prompty.py              wszystkie instrukcje dla modelu
  potok.py                kolejność kroków i rundy zapytań
  __main__.py             wiersz poleceń
praca/lalka/
  rozdzialy.json          tekst podzielony na rozdziały i akapity (tworzy krok 1, poza repo)
  odpowiedzi/*.json       odpowiedzi modelu (pamięć podręczna, w repo)
  statystyki.json         wyniki oceny potoku
  pochodzenie.txt         kto przygotował odpowiedzi w tym przebiegu
wizualizacja/
  index.html, wstegi.js, wstegi.css   wykres (SVG, bez bibliotek)
  dane/lalka.json         dane wykresu (wynik kroku 4)
  dane/lalka.en.json      kopia słownika EN (krok 4), wczytywana przy ?lang=en
  dane/lalka/T*.json      tekst rozdziałów do zakładki „Tekst rozdziału” (tworzy krok 4, poza repo)
tests/                    testy jednostkowe (pytest)
```

## Jak uruchomić

Potrzebny Python 3.11+ i [uv](https://docs.astral.sh/uv/).

```bash
uv venv && uv pip install -e ".[dev]"
uv run python -m wstegi przygotuj lalka          # krok 1: pobiera tekst, sprawdza liczbę rozdziałów
uv run python -m wstegi uruchom lalka            # kroki 2–4 przez Claude API
uv run python -m wstegi podglad                  # wykres na http://localhost:8000
uv run pytest -q
```

Poświadczenia do Claude API: `ant auth login` albo zmienna `ANTHROPIC_API_KEY`.

**Odpowiedzi modelu są w repozytorium** (`praca/lalka/odpowiedzi/`). Polecenie `uruchom`
najpierw szuka odpowiedzi na dysku i pyta model tylko o brakujące, więc na gotowych
odpowiedziach przebiega bez klucza i bez kosztów. Żeby policzyć wszystko od nowa, usuń ten katalog.

### Tryb plików (bez klucza API)

```bash
uv run python -m wstegi uruchom lalka --llm pliki
```

Potok zapisuje każde zapytanie do `praca/lalka/zapytania/<id>.txt` (instrukcja, schemat JSON,
treść) i kończy się kodem 3 z listą brakujących odpowiedzi. Odpowiedź w postaci JSON trafia do
`praca/lalka/odpowiedzi/<id>.json`; sprawdzisz ją poleceniem
`uv run python -m wstegi sprawdz lalka <id>`. Potem uruchamiasz potok ponownie: przejdzie do
następnej rundy. Odpowiedzi może przygotować człowiek z czatem albo agent, np. Claude Code.
`sprawdz` kontroluje tylko zgodność ze schematem: cytaty i granice scen poprawia potok, tak samo
w obu trybach, żeby statystyki były porównywalne.

### Inne polecenia

```bash
uv run python -m wstegi status lalka                          # które zapytania czekają
uv run python -m wstegi pytaj lalka "Gdzie Wokulski poznaje Geista?"   # „Zapytaj model”
uv run python -m wstegi porownaj lalka praca/porownanie/haiku-5-5      # sceny i cytaty innego modelu
uv run python -m wstegi strona lalka ../PrivateLandpage/public/blog/lalka-wstegi-fabuly/wstegi \
    --kanoniczny https://gortowski.pl/blog/lalka-wstegi-fabuly/  # kopia wykresu na stronę
```

`porownaj` liczy dla odpowiedzi z innego katalogu to samo co potok w kroku 2: liczbę scen,
poprawki granic i trafność cytatów. Tak sprawdzamy, czy pętle korekcyjne są potrzebne przy
danym modelu (katalog `praca/porownanie/`).

## Potok

| Krok | Co robi | Kto |
|---|---|---|
| 1 | Tekst z Wolnych Lektur → 38 rozdziałów, 10 656 akapitów | kod (wzorzec + liczba rozdziałów wpisana ręcznie) |
| 2 | Rozdział → sceny: granice, tytuł, streszczenie, miejsce, konflikt, ważność, nastrój, postacie (emocje, cytat), motywy | model, 1 zapytanie na rozdział |
| pętla | Granice scen bez luk i nakładek | kod |
| pętla | Cytat musi dosłownie wystąpić w tekście (po ujednoliceniu cudzysłowów i myślników); inaczej zastępuje go wyjaśnienie | kod |
| pętla | Duplikaty postaci, miejsc i motywów („pan Ignacy” = „Ignacy Rzecki”) | model korekt |
| 3 | Streszczenia rozdziałów i relacje par postaci; opis, grupa, kolor i cytat postaci; opis i cytat miejsca | model |
| pętla | Duplikaty grup postaci | model korekt |
| ocena | Typ granicy każdej sceny (miejsce, postacie, czas, uwaga, działanie) | model |
| wymiary | Ranking postaci w scenach według cechy; kategoria postaci do kolorowania; przykładowe pytania | model |
| 4 | `wizualizacja/dane/lalka.json` + tekst rozdziałów | kod |

Cytat reprezentatywny dla postaci i miejsca model wybiera **po numerze z listy cytatów już
sprawdzonych w tekście**, więc w opisach postaci nie ma zmyślonych cytatów.

## Najważniejsze decyzje

- **Scena = zmiana miejsca.** Tę definicję przyjęli autorzy Story Ribbons z literaturoznawcami.
  Model i tak czasem dzieli z innych powodów; mierzymy to (typy granic w `statystyki.json`).
- **Claude Opus 5.5 jako model domyślny** (`ksiazki/lalka.toml`). Tańszy przebieg: zmień `model`
  na `claude-sonnet-5-5` albo `claude-haiku-5-5`. Zapytania idą przez structured outputs
  (`output_config.format` ze schematem z pydantic), streaming i `fallbacks="default"`.
- **Wymiary liczone z góry.** Story Ribbons pyta model na żywo („uszereguj według cechy X”).
  Strona statyczna nie ma serwera, więc cechy, kategorie i pytania są w konfiguracji.
- **Kolor domyślny: siedem najczęstszych postaci** z palety sprawdzonej walidatorem (różnice
  barw przy daltonizmie, oba motywy), reszta szara. Kolejność wg liczby scen w całej powieści,
  więc filtr liczby postaci nie przemalowuje wstęg. Kolor wg grupy okazał się zły: model wrzucił
  trzech głównych bohaterów do jednej grupy. Grupy i kolory od modelu są opcjami.
- **Wstęga = linia środkowa z obrysem**, nie zamknięty kształt: strome przejścia między
  odległymi miejscami nie chudną. Pod każdą wstęgą pierścień w kolorze tła.
- **Ważność w rozdziale = średnia ważność ze scen ważona ich długością** (nieobecność = 0).
  Maksimum ze scen dawało remisy: główne postacie mają 1,0 prawie w każdym rozdziale.
- **Wersja angielska wykresu (`?lang=en`).** Interfejs przez `T(pl, en)` w `wstegi.js`, krótkie
  słowniki danych z `ksiazki/lalka.en.json` (tłumaczenie: Claude, 2026-12-11). Tytuły scen,
  streszczenia, emocje i cytaty zostają po polsku: to wynik modelu, a cytaty muszą być dosłowne.
- **Oś miejsc dobiera liczbę wierszy sama** (do 16): kandydaci wg liczby scen w powieści,
  najrzadsze trafiają do „inne miejsca”, aż wstęga ma co najmniej 5 px.
- **Tekstu powieści nie ma w repo.** Krok 1 pobiera go z Wolnych Lektur, krok 4 kopiuje
  rozdziały do wizualizacji. Tekst „Lalki” jest
  w domenie publicznej; opracowanie Wolnych Lektur jest na Licencji Wolnej Sztuki 1.3.

## Stan prac

- 2026-12-11: pierwsza wersja potoku i wizualizacji; przebieg dla „Lalki” w trybie plików:
  odpowiedzi przygotowali agenci Claude Code (Claude Opus 5.5), każdy na podstawie lektury
  rozdziału, bez narzędzi do sprawdzania cytatów. Przy grupowaniu duplikatów agenci mogli
  sprawdzić kodem, czy każda nazwa trafiła do grupy (model w API tego nie zrobi; potok i tak
  dopisuje pominięte nazwy). Tryb API przetestowany na atrapie SDK
  (`tests/test_potok.py`), bez prawdziwego wywołania.
- Wynik przebiegu: 434 sceny, 2324 cytaty (wszystkie dosłowne), 0 poprawek granic scen,
  duplikaty: postacie 267 → 223, miejsca 260 → 28, motywy 343 → 38 (`praca/lalka/statystyki.json`).
- Porównanie modeli (`praca/porownanie/`, polecenie `porownaj`): te same 3 rozdziały
  (T1-04, T1-10, T2-03) — Opus 5.5: 42 sceny, 212 cytatów; Haiku 5.5: 68 scen, 239 cytatów;
  w obu 100% dosłownych (po zmianie porównania na niewrażliwe na wielkość liter).
- Znane błędy danych: „Szlangbaum” przypisany synowi także tam, gdzie chodzi o ojca
  (mapowanie nazw jest globalne); pod „Leon” dwie różne osoby.
- 2026-12-11: wersja angielska wykresu; wykres i oba wpisy (PL/EN) opublikowane na gortowski.pl
  (wpisy `wstegi-fabuly-jak-zrobic` i `lalka-wstegi-fabuly`).
- Do zrobienia: przebieg przez API i porównanie wyników obu trybów; mapowanie nazw
  z kontekstem rozdziału; widok kilku książek naraz.

## Licencja

Kod: MIT. Dane w `praca/` i `wizualizacja/dane/` zawierają cytaty z „Lalki” (domena publiczna)
w opracowaniu Wolnych Lektur (Licencja Wolnej Sztuki 1.3).
