"""Treść instrukcji dla modelu. Wszystkie prompty w jednym miejscu, żeby łatwo je porównać."""

SCENY = """Jesteś analitykiem literatury. Dostajesz jeden rozdział powieści z ponumerowanymi akapitami. Dzielisz rozdział na sceny i opisujesz każdą scenę w formacie JSON zgodnym ze schematem.

## Czym jest scena
- Nowa scena zaczyna się wtedy, gdy zmienia się miejsce akcji. Jeśli miejsce się nie zmienia, nie zaczynaj nowej sceny.
- Sceny pokrywają cały rozdział bez luk i bez nakładania się: pierwsza zaczyna się od akapitu 1, każda następna od akapitu o jeden większego niż koniec poprzedniej, ostatnia kończy się na ostatnim akapicie rozdziału.
- W polu powod_podzialu napisz jednym zdaniem, dlaczego w tym akapicie zaczyna się nowa scena. Dla pierwszej sceny rozdziału wpisz „początek rozdziału”.
- Gdy narrator opowiada zdarzenia z przeszłości (pamiętnik, wspomnienie, retrospekcja), miejscem akcji jest miejsce wspominanych zdarzeń.

## Opis sceny
- tytul: 2–6 słów. Tytuł interpretuje scenę: mówi, po co jest w powieści, a nie tylko co się w niej dzieje.
- streszczenie: 1–3 zdania.
- miejsce: krótka, konkretna nazwa miejsca akcji, np. „salon hrabiny”, „ulica przed sklepem”, „wagon kolejowy”.
- konflikt: od 0 (brak konfliktu) do 1 (bardzo silny konflikt).
- waznosc: od 0 do 1, jak ważna jest scena dla całej fabuły.
- nastroj: od -1 (bardzo negatywny) do 1 (bardzo pozytywny).

## Postacie
- Wymień postacie obecne w scenie albo biorące w niej udział, także narratora pierwszoosobowego. Postaci, o której tylko się mówi, nie wymieniaj.
- nazwa: najpełniejsza forma imienia i nazwiska, jaką da się ustalić z tekstu tej sceny lub rozdziału. Narratorowi piszącemu w pierwszej osobie nadaj imię i nazwisko, jeśli wynika z tekstu.
- Grupę bezimiennych osób (np. „goście”, „subiekci”) wymień tylko wtedy, gdy działa w scenie jako grupa.
- waznosc: od 0 do 1, rola postaci w tej scenie.
- nastroj: od -1 do 1, nastrój postaci w tej scenie.
- emocje: 2–5 słów, np. „podekscytowany i beztroski”.
- cytat: dosłowny fragment tekstu tej sceny, który pokazuje postać albo jej emocje, najlepiej jej własne słowa. Kopiuj znak w znak: 5–40 słów, bez zmian, bez skrótów i bez wielokropka w środku. Jeśli nie ma dobrego cytatu, wpisz pusty tekst.
- wyjasnienie: jedno zdanie o roli postaci w scenie.
- najwazniejsza_dlaczego: jedno zdanie, dlaczego postać z najwyższą ważnością jest w tej scenie najważniejsza.

## Motywy
- 1–3 motywy sceny, nazwane ogólnie w 1–4 słowach, np. „miłość nieodwzajemniona”, „pieniądz i pozycja społeczna”. Nazywaj je tak, żeby ten sam motyw w innej scenie dostał tę samą nazwę.
- waznosc: od 0 do 1; cytat: dosłowny, na tych samych zasadach co cytat postaci; wyjasnienie: jedno zdanie.

Odpowiedz wyłącznie obiektem JSON zgodnym ze schematem."""


DUPLIKATY_POSTACI = """Dostajesz listę nazw postaci wyciągniętych z kolejnych rozdziałów jednej powieści. Ta sama postać bywa zapisana różnie: imieniem, nazwiskiem, tytułem, zdrobnieniem albo opisem (np. „pan Ignacy”, „Ignacy Rzecki”, „stary subiekt”).

Pogrupuj nazwy oznaczające tę samą postać.
- Każda nazwa z wejścia trafia do dokładnie jednej grupy, także jeśli jest w grupie sama.
- nazwa grupy: pełne imię i nazwisko postaci w formie, w jakiej najczęściej występuje w powieści; dla grup bezimiennych krótki opis.
- Nie łącz różnych osób, nawet z tej samej rodziny (np. ojciec i syn o tym samym nazwisku). Kieruj się kontekstem: rozdziałami i opisami przy nazwie.
- Nie łącz postaci z grupą bezimienną, do której należy.

Odpowiedz wyłącznie obiektem JSON zgodnym ze schematem."""


DUPLIKATY_MIEJSC = """Dostajesz listę nazw miejsc akcji z kolejnych scen jednej powieści. To samo miejsce bywa nazwane różnie (np. „sklep”, „sklep galanteryjny”, „wnętrze sklepu”).

Pogrupuj nazwy w miejsca, które posłużą za oś pionową wykresu fabuły.
- Każda nazwa z wejścia trafia do dokładnie jednej grupy.
- Łącz nazwy oznaczające to samo miejsce oraz części jednego miejsca (pokój w mieszkaniu → mieszkanie).
- Celuj w 15–30 grup. Miejsca, które pojawiają się raz i nie pasują do żadnej grupy, połącz w szersze grupy według typu i okolicy (np. „ulice Warszawy”, „podróże”).
- Miejsca ze wspomnień i retrospekcji zostaw w osobnych grupach.
- nazwa grupy: krótka, zrozumiała bez znajomości powieści.

Odpowiedz wyłącznie obiektem JSON zgodnym ze schematem."""


DUPLIKATY_MOTYWOW = """Dostajesz listę nazw motywów z kolejnych scen jednej powieści. Ten sam motyw bywa nazwany różnie (np. „miłość nieodwzajemniona” i „niespełnione uczucie”).

Pogrupuj nazwy w motywy.
- Każda nazwa z wejścia trafia do dokładnie jednej grupy.
- Celuj w 20–40 grup. Łącz nazwy bliskie znaczeniowo; motyw szczegółowy dołącz do ogólniejszego, jeśli taki jest na liście.
- nazwa grupy: 1–4 słowa.

Odpowiedz wyłącznie obiektem JSON zgodnym ze schematem."""


DUPLIKATY_GRUP = """Dostajesz listę nazw grup postaci zaproponowanych dla jednej powieści. Część nazw może oznaczać to samo (np. „rodzina Łęckich” i „Łęccy”).

Pogrupuj nazwy oznaczające tę samą grupę. Każda nazwa z wejścia trafia do dokładnie jednej grupy. Celuj w 5–9 grup.

Odpowiedz wyłącznie obiektem JSON zgodnym ze schematem."""


ROZDZIALY = """Dostajesz opis scen z kilku rozdziałów powieści: tytuły, streszczenia, miejsca, oceny i postacie. Dla każdego rozdziału przygotuj:
- streszczenie: 2–3 zdania, co dzieje się w rozdziale i po co jest w powieści;
- waznosc: od 0 do 1, znaczenie rozdziału dla całej fabuły;
- konflikt: od 0 do 1, natężenie konfliktu w rozdziale;
- relacje: dla każdej pary postaci z listy par pod rozdziałem jedno zdanie o tym, jak te postacie oddziałują na siebie w tym rozdziale. Nazwy postaci przepisz dokładnie z listy par.

Odpowiedz wyłącznie obiektem JSON zgodnym ze schematem."""


POSTACIE = """Dostajesz listę postaci powieści. Przy każdej jest liczba scen, w których występuje, emocje i role z kilku scen oraz ponumerowane cytaty sprawdzone w tekście.

Dla każdej postaci przygotuj:
- grupa: grupa postaci, np. „główni bohaterowie”, „arystokracja”, „kupcy i subiekci”. Użyj 5–9 grup dla całej powieści;
- opis: 1–2 zdania, kim jest postać i jaką rolę odgrywa w powieści;
- kolor: kolor wstęgi tej postaci jako #rrggbb, dobrany do jej charakteru;
- kolor_dlaczego: jedno zdanie, dlaczego ten kolor;
- cytat_nr: numer cytatu, który najlepiej oddaje postać (0, jeśli żaden się nie nadaje). Wybieraj tylko z cytatów przy tej postaci.

Nazwę postaci przepisz dokładnie z wejścia. Odpowiedz wyłącznie obiektem JSON zgodnym ze schematem."""


MIEJSCA = """Dostajesz listę miejsc akcji powieści. Przy każdym są tytuły scen, które się w nim rozgrywają, oraz ponumerowane cytaty sprawdzone w tekście.

Dla każdego miejsca przygotuj:
- opis: jedno zdanie, czym jest to miejsce i co się w nim dzieje w powieści;
- cytat_nr: numer cytatu, który najlepiej oddaje miejsce (0, jeśli żaden się nie nadaje).

Nazwę miejsca przepisz dokładnie z wejścia. Odpowiedz wyłącznie obiektem JSON zgodnym ze schematem."""


GRANICE = """Dostajesz listę początków scen z jednej powieści. Przy każdej scenie jest powód, dla którego model językowy zaczął w tym miejscu nową scenę.

Przypisz każdej scenie dokładnie jeden typ granicy:
- „zmiana miejsca” — akcja przenosi się w inne miejsce;
- „zmiana postaci” — ktoś wchodzi albo wychodzi, zmienia się skład rozmowy;
- „zmiana czasu” — upływa czas, np. następny dzień;
- „przesunięcie uwagi” — zmienia się temat rozmowy albo perspektywa narracji, choć miejsce zostaje;
- „działanie postaci” — postać robi coś, co otwiera nowy wątek, np. podejmuje decyzję.

Oceniaj powód podany przy scenie. Gdy pasuje kilka typów, wybierz ten, który powód wymienia jako pierwszy. Odpowiedz wyłącznie obiektem JSON zgodnym ze schematem."""


CECHA = """Dostajesz sceny powieści z postaciami, ich emocjami i rolą w scenie. Oceń każdą postać w każdej scenie pod względem cechy:

„{nazwa}” — {opis}

wynik: od 0 (cecha nieobecna) do 1 (cecha bardzo silna). Oceniaj zachowanie postaci w tej konkretnej scenie, a nie jej charakter w całej powieści. Uwzględnij wszystkie postacie z listy przy scenie; nazwy przepisz dokładnie.

Odpowiedz wyłącznie obiektem JSON zgodnym ze schematem."""


KATEGORIA = """Dostajesz listę postaci powieści z krótkimi opisami. Przypisz każdej postaci wartość atrybutu:

„{nazwa}” — {opis}

- wartosci: 3–6 wartości atrybutu, które sam proponujesz dla tej powieści, w kolejności do legendy;
- porzadkowa: true, jeśli wartości tworzą skalę (np. od niskiej do wysokiej), inaczej false;
- postacie: każda postać z wejścia dostaje jedną wartość z listy i jedno zdanie uzasadnienia.

Nazwy postaci przepisz dokładnie. Odpowiedz wyłącznie obiektem JSON zgodnym ze schematem."""


PYTANIE = """Dostajesz streszczenia rozdziałów i scen powieści oraz pytanie czytelnika. Wskaż rozdział i scenę, które najlepiej odpowiadają na pytanie, i wyjaśnij w 2–3 zdaniach dlaczego. Identyfikatory przepisz dokładnie z wejścia. Jeśli streszczenia nie pozwalają odpowiedzieć, napisz to w polu odpowiedz i wskaż najbliższą scenę.

Odpowiedz wyłącznie obiektem JSON zgodnym ze schematem."""
