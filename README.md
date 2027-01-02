# Co w Rybniku

Strona, która zbiera wydarzenia z Rybnika i okolic w jednym miejscu: domy kultury, biblioteka, teatr i miejski kalendarz. Ma filtr „za darmo”, kategorie, dzielnice, widok miesięczny i przycisk „dodaj do kalendarza”.

Program (Python) pobiera dane ze stron instytucji, łączy duplikaty i zapisuje `site/events.json` (wydarzenia) `site/courses.json` (zajęcia stałe) `site/birthdays.json` (miejsca na urodziny) oraz `site/places.json` (miejsca na wycieczki). Strona (`site/`) to zwykłe pliki HTML, CSS i JS, bez frameworków i bez serwera.

## Źródła w tej wersji

| Źródło | Jak czytamy |
|---|---|
| Kalendarz Urzędu Miasta (rybnik.eu) | JSON + strona każdego wydarzenia |
| Dom Kultury Chwałowice | strona „Repertuar” (tekst, parsowany regułami) |
| Dom Kultury Boguszowice | API kalendarza WordPressa (The Events Calendar) |
| Biblioteka Publiczna w Rybniku | API WordPressa (data, godzina i „za darmo” są w danych; gdy pole daty jest puste, termin czytamy z tekstu wpisu). Cykle „Tu czytamy” i „Tu Kino” są w kategorii „Dla dzieci” |
| Teatr Ziemi Rybnickiej | lista wydarzeń na stronie teatru: spektakle, koncerty, kino DKF Ekran, wystawy, Harcówka |
| Galeria Sztuki Rzeczna | WordPress API strony galerii (miesięczny program, cykl „Rodzinne soboty”) + lista aktualnych wystaw |
| Zabytkowa Kopalnia Ignacy | publiczna mapa strony (sitemap) → strony ostatnich wydarzeń (data, miejsce, bilety); API WordPressa jest tam zamknięte, więc go nie używamy |
| Edukatorium Juliusz | lista „Aktualności” na juliusz.eu i podstrony wydarzeń (opis, wiek, cena, zapisy); pozycje bez daty pomijane |
| Focus Park Rybnik | lista wydarzeń na focuspark.pl i strona każdego przyszłego wydarzenia (pełny zakres dat, godzina koncertu, wstęp wolny); reklamy centrum pomijane |
| Gazeta Rybnicka, wiadomości | kanał RSS i działy „Biznes” oraz „Kultura i rozrywka” na rybnicka.eu: wydarzenia, których nie ma w kalendarzach (centra handlowe, firmy, stowarzyszenia). Data, godziny i miejsce z tekstu artykułu, więc to zgadywanie: wynik ma adnotację i najniższy priorytet |
| MOK Radlin | tabela w kalendarzu na stronie |
| Wpisy ręczne (`data/manual.json`, formularz na GitHubie) | np. wydarzenia z Facebooka, Bazalab |
| Publiczne kalendarze iCal / Google (`data/ical_sources.json`) | dowolne miejsce, które takie ma |
| Twoje wydarzenia z Facebooka (kalendarz iCal, sekret `FB_ICAL_URL`) | wydarzenia oznaczone „Zainteresowany”; opcjonalne |

Zajęcia dla dzieci mają osobną zakładkę, opisaną niżej w części „Zakładka Zajęcia”.

Wydarzenie widoczne w kilku źródłach (np. koncert w teatrze jest i w kalendarzu miasta, i na stronie teatru) jest łączone w jedno, z linkami do wszystkich źródeł.

## Uruchomienie na swoim komputerze

```bash
pip install -r requirements.txt
python -m pytest -q            # testy parserów na zapisanych próbkach stron
python -m scraper.run          # pobiera dane, tworzy site/events.json i site/rybnik.ics
python -m http.server -d site  # strona pod http://localhost:8000
```

Podgląd bez internetu, na danych z plików testowych: `python tools/make_sample.py`.

## Publikacja za darmo (GitHub Pages)

1. Załóż repozytorium na GitHubie i wgraj ten folder.
2. Ustawienia repozytorium, Pages, Source: **GitHub Actions**.
3. Zakładka Actions, workflow „Odśwież wydarzenia i opublikuj stronę”, przycisk **Run workflow**.

Potem workflow działa sam 4 razy dziennie. Ostatnie dobre dane każdego źródła zapisują się w `data/raw/`, więc gdy jakaś strona zmieni układ i parser przestanie działać, kalendarz nie opróżnia się. Zamiast tego źródło dostaje w stopce strony adnotację „chwilowo bez aktualizacji”, a w logu Actions pojawia się ostrzeżenie.

## Wydarzenia z Facebooka i od znajomych (z telefonu)

Stron i wydarzeń na Facebooku nie czytamy automatycznie (jedyny wyjątek to Twój własny kalendarz, opis niżej). Wymaga logowania (nawet publiczne strony pokazują ekran logowania), jest wbrew regulaminowi i często się psuje. Zamiast tego jest formularz:

1. W repozytorium na GitHubie wejdź w **Issues, New issue, Dodaj wydarzenie**.
2. Wpisz tytuł, datę, miejsce i wklej link do wydarzenia na Facebooku.
3. Wyślij. Po minucie–dwóch zgłoszenie zamknie się samo z komentarzem „Dodane”, a strona odświeży się po kilku minutach. Jeśli data jest w złym formacie, bot napisze w komentarzu, co poprawić.

Działa tylko dla zgłoszeń właściciela i współpracowników repozytorium, więc nikt obcy nie dopisze nic do strony.

Ten sam efekt da ręczna edycja `data/manual.json` (wzór w `data/manual.example.json`; wymagane pola: `title`, `start`, `url`). Wpisy ręczne wygrywają z automatycznymi, gdy dotyczą tego samego wydarzenia. Linki w tych wpisach muszą zaczynać się od `https://`.

### Szybciej: link z Facebooka prosto do formularza

Adres formularza przyjmuje wypełnione pola. Zapisz sobie w telefonie zakładkę (podmień `UŻYTKOWNIK/REPO`) i doklejaj link do wydarzenia na końcu:

`https://github.com/UŻYTKOWNIK/REPO/issues/new?template=wydarzenie.yml&link=`

Wtedy zostaje tylko wpisać datę i tytuł.

## Miejsca z kalendarzem Google lub iCal

Jeśli organizator (albo Ty) prowadzi **publiczny kalendarz Google** z wydarzeniami, strona może go czytać sama i nowe wpisy pojawiają się bez żadnej pracy. Dotyczy to też kalendarzy w formacie `.ics` z dowolnej strony.

1. W Kalendarzu Google: Ustawienia kalendarza, Uprawnienia dostępu, „Udostępnij publicznie”, potem w sekcji „Integracja kalendarza” skopiuj **Publiczny adres URL w formacie iCal**.
2. Dopisz go w `data/ical_sources.json` (wzór w `data/ical_sources.example.json`): nazwa, adres `.ics`, link do strony miejsca, opcjonalnie miejsce i „za darmo”.
3. Wydarzenia powtarzalne (np. „co czwartek”) są rozwijane na najbliższe pół roku.

## Facebook: Twój kalendarz „Wydarzenia”

Facebooka nie czytamy bezpośrednio (wymaga logowania, a regulamin zabrania automatycznego pobierania). Jest za to oficjalna droga: Facebook sam udostępnia **Twoje wydarzenia jako kalendarz iCal** i strona może go czytać co kilka godzin.

Do kalendarza trafia to, co Ty oznaczysz **„Zainteresowany”** albo **„Weźmiesz udział”**, oraz zaproszenia. Wystarczy więc raz odwiedzić strony Bazalabu, Odysei, Halo! Rybnik i klikać na ich wydarzeniach „Zainteresowany”, a reszta dzieje się sama.

1. Wejdź na **facebook.com w przeglądarce na komputerze** (w aplikacji tej opcji nie ma): Wydarzenia, potem „Twoje wydarzenia” i przycisk **„Dodaj do kalendarza”**. Kliknij go prawym przyciskiem myszy i wybierz „Kopiuj adres linku”. Adres wygląda jak `https://www.facebook.com/events/ical/upcoming/?uid=…&key=…`.
2. W repozytorium na GitHubie: Settings, Secrets and variables, Actions, **New repository secret**. Nazwa: `FB_ICAL_URL`, wartość: skopiowany adres.
3. Gotowe. Wpis „facebook” jest już w `data/ical_sources.json` i budzi się dopiero, gdy sekret istnieje.

Ważne:

- **Adres zawiera tajny klucz, więc to hasło do Twoich wydarzeń.** Nie wklejaj go do plików w repozytorium ani na czat. Trzymamy go tylko w sekrecie GitHuba, a dane z tego źródła nie są zapisywane w repozytorium ani nie pokazują adresu w komunikatach o błędach. Gdyby wyciekł, usuń sekret i sprawdź w Facebooku, czy da się unieważnić stary adres (nie sprawdzałem, czy taka opcja jest).
- Wydarzenia bez miejsca (np. urodziny znajomych) są pomijane (`require_location`). Dodatkowe wykluczenia: pole `exclude_regex` w `data/ical_sources.json`.
- Ta funkcja Facebooka jest od lat „po cichu” wygaszana. Forum Apple opisuje ją jako wciąż działającą, ale rzadziej widoczną. Jeśli przycisk zniknie, źródło po prostu przestanie coś dodawać, reszta strony działa dalej.
- Strony wydarzeń organizatorów, których nie obserwujesz ani nie oznaczasz, tą drogą się nie pojawią.

## Zakładka „Zajęcia” (filtr wieku dziecka)

Zajęcia stałe (rytmika, ceramika, taniec, akrobatyka) to nie wydarzenia z datą, więc mają osobną zakładkę i osobny plik `site/courses.json`. Wpisujesz wiek dziecka w latach i miesiącach, a strona pokazuje tylko zajęcia, których przedział wieku go obejmuje. Zajęcia bez podanego wieku zostają na liście z oznaczeniem „wiek nie podany”, żeby niczego nie zgubić. Jeśli wiek jest tylko w opisie (np. „dla dzieci 4–6 lat”), program wyciąga go z opisu sam. Dzień bez godziny dostaje dopisek „godzina nie podana”. Zajęcia tylko dla dorosłych są ukryte, dopóki nie włączysz „Także dla dorosłych”. Dodatkowo filtrujesz po cenie („Cena do … zł”), dniu tygodnia, mieście, rodzaju i tekście. Ustawienia zapisują się w adresie strony (`#tab=zajecia&lata=3&mies=2`), więc można je dodać do zakładek.

**Widok po dniach tygodnia.** Lista jest podzielona na poniedziałek, wtorek i tak dalej, a w każdym dniu zajęcia stoją po godzinie rozpoczęcia. Zajęcia na kilka dni są pod każdym z nich (przy wierszu jest wtedy „też: wt, pt”). Przyciski „Wolne dni” (pn–nd) zostawiają tylko wybrane dni, w adresie to `dni=1|3` (0 = poniedziałek). Zajęcia bez podanego dnia są na końcu w grupie „Dzień nie podany”. Przy filtrowaniu po dniach te bez dnia są pomijane i strona mówi, ile ich jest.

**Multisport.** Przycisk „Multisport” (obok „Także dla dorosłych”) zostawia tylko zajęcia, przy których organizator albo oficjalna wyszukiwarka Multisport podaje, że karta jest przyjmowana, a przy takich zajęciach jest ciemnofioletowy znacznik. W danych ręcznych wystarczy dopisać `"multisport": true`, a w polu `note` to, czego karta dotyczy (np. dopłaty albo limit wejść). Znacznik nie znaczy, że karta dziecięca (Kids lub Kids Aqua) obejmuje każdą grupę, więc przed zapisem trzeba zapytać w obiekcie. Na razie mają go Magma Fitness & Kids i Szkoła Tańca Rondo. Nad listą zajęć jest zwinięty blok „Gdzie działa karta Multisport Kids” z obiektami z oficjalnej wyszukiwarki (baseny, lodowisko, wrotkarnia, trampoliny, kluby fitness). Dane są w `data/multisport.json` (kontroluje je `scraper/multisport.py`, a program dokłada je do `site/courses.json` jako `multisport_places`). Wyszukiwarka Multisport ładuje wyniki skryptem, więc listę odczytano przeglądarką i trzeba ją odświeżać ręcznie; data sprawdzenia i źródło są w pliku.

**Kolory kategorii.** Każda kategoria ma stały kolor (pasek z lewej strony wiersza, kropka przy nazwie i na przycisku filtra): sport zielony, taniec różowy, edukacja niebieska, sztuka i rękodzieło pomarańczowa, muzyka fioletowa, teatr bordowy, reszta szara. „Pływanie” i „Piłka nożna” są podkategoriami sportu: mają własne przyciski, ale ten sam zielony kolor. Kolory są w `site/zajecia.js` (`CAT_COLOR`).

**Strony ładowane skryptem (ActiveNow).** Część organizatorów (na razie Lionki, szkoła Misiek i Duda Sport) pokazuje harmonogram przez system zapisów ActiveNow, którego zwykłe pobranie strony nie widzi. `scraper/render_fetch.py` otwiera taką stronę przeglądarką bez ekranu (Playwright, krok w GitHub Actions), czeka na harmonogram i zapisuje widoczny tekst do `data/raw/rendered/<klucz>.txt`. Lista stron jest w `data/rendered_pages.json`. `scraper/activenow.py` czyta ten tekst: dni, godziny, mały i duży basen, terminy kursów. Wpis w `data/courses.json` z polem `"auto": {"source": "lionki", "venue": "elektrownia", "kind": "ogolne"}` dostaje stamtąd harmonogram, a cenę, wiek i opis zachowuje z pliku. Rodzaje grup wynikają z nazwy grupy na stronie (`activenow.classify`: Lionki `ogolne`, `od3lat`, `maluchy`, `simby`, Misiek `podstawowa`, `doskonalenie`, `sekcja`). Układ widżetu bywa różny (Lionki pokazują daty kursów, Misiek nie, a jego karty stoją pod nagłówkami dni), parser obsługuje oba. Pole `venue` w `auto` jest opcjonalne: bez niego nie filtrujemy po basenie. Duda Sport ma osobną stronę zapisów z filtrem „Miejsce”: w `rendered_pages.json` pole `filter` każe przeglądarce przejść po wartościach filtra, a wpisy wybierają basen polem `auto.place` i grupę polem `auto.label` (wyrażenie regularne dla nazwy grupy). `auto.price: true` bierze cenę z harmonogramu, `auto.plain: true` pomija w godzinach nazwę poziomu. Grupy z harmonogramu, których nie ma w żadnym wpisie, trafiają do logu Actions jako `::notice::`, więc nowe zajęcia nie przepadną po cichu. Żeby dodać kolejną szkołę z ActiveNow: wpis w `data/rendered_pages.json`, wpisy w `data/courses.json` z polem `auto` i test na zapisanej stronie. Gdy pobranie się nie uda, strona nie ma harmonogramu albo wszystkie kursy w tekście już się skończyły, zostają ostatnie dobre dane albo wpis ręczny, a w logu jest ostrzeżenie. Lokalnie: `pip install -r requirements-render.txt && python -m playwright install chromium && python -m scraper.render_fetch --force`.

**Wiek.** Program zamienia opisy typu „od 6 miesięcy do 6 lat”, „3-6 lat”, „od 7 lat do 12 lat i 11 miesięcy”, „do 4 lat” na przedział w miesiącach (kod: `scraper/ages.py`, z testami). Granice są włącznie: dziecko w wieku 6 lat ma jeszcze zajęcia „do 6 lat”. Jeśli zajęcia mają kilka grup wiekowych w opisie (np. „Mini Nutki 6 miesięcy-2 lat” i „Półnutki 3-6 lat”), każda grupa jest osobnym wpisem, żeby filtr nie pokazywał zajęć dla dwulatków rodzicowi czterolatka.

**Źródła zajęć**

| Źródło | Jak czytamy |
|---|---|
| Strefa Zajęć (strefazajec.pl) | lista zajęć każdej instytucji (DK Boguszowice, DK Chwałowice, DK Niedobczyce, Industrialne Centrum Kultury, Teatr Ziemi Rybnickiej, MOK Radlin, Rydułtowskie CK i kilka innych z okolicy) plus strona szczegółów każdego kursu: wiek, dni i godziny, cena, wolne miejsca |
| Wpisy ręczne (`data/courses.json`) | organizatorzy, którzy nie mają czytelnej strony albo wrzucają grafik na Facebooka lub TikToka. Na start: Klub Rodzica (zajęcia w Formini i w MOK Radlin), Formini / Dance4Kids, Masterworks Dance Studio, judo (Kejza Team, Polonia), szachy (Miejski Klub Szachowy, Zefir), MAMINKA, Kreatywne Dzieci, Zespół Edukacyjno-Artystyczny Przygoda (grupy z wiekiem, bez godzin, bo plan jest w pomieszanych PDF-ach), Magma Fitness & Kids (grafik i cennik odczytane z publicznego systemu FITSSEY), Kejza Team i Masterworks (grafiki są obrazkami na stronach klubów, odczytane i wpisane ręcznie), piłka nożna (UKS RAP Rybnik z pełnym grafikiem tygodnia i opłatami, MTS Rybnik bez dni), nauka pływania (Lionki na pływalniach Elektrowni Rybnik i Akwarium, Akademia Dobrej Formy, Duda Sport, lista pozostałych szkół z pływalni Akwarium; godzin i cen brakuje tam, gdzie organizator ich nie podaje) |

**Cena.** Program zamienia tekst ceny na liczbę (`scraper/prices.py`, z testami): bierze pierwszą kwotę, więc w opisie zaczynaj od ceny podstawowej („690 zł za turnus, 50 zł mniej za drugie dziecko”), a zniżki podawaj potem. Zapamiętuje też jednostkę (turnus, miesiąc, zajęcie). Filtr „Cena do … zł” chowa droższe pozycje, a pozycje bez podanej ceny zostają w grupie na dole („Wiek lub cena nie są podane”), żeby niczego nie zgubić. Wpisanie 0 zostawia tylko zajęcia bezpłatne. Przy zajęciach ceny bywają za miesiąc albo za jedno zajęcie, więc filtr jest orientacyjny, a w zakładce Półkolonie wszystkie ceny są za turnus. Cena turnusu (np. osobna cena grupy wiekowej u Twojego Robota) ma pierwszeństwo przed ceną całej półkolonii.

Identyfikatory organizatorów w Strefie Zajęć program ustala sam po nazwie z filtra „Organizator”, więc nie trzeba ich wpisywać. Jeden przebieg to kilkadziesiąt zapytań (lista + strony szczegółów), z pauzami. Kursy online i zakończone są pomijane.

**Ręczne zajęcia** dopisujesz do `data/courses.json`. Wymagane: `title`, `provider`, `url`. Reszta jest opcjonalna:

```json
{
  "title": "Kreatywne Rączki",
  "provider": "Kreatywne Dzieci",
  "url": "https://kd-kreatywnedzieci.pl/plan-zajec/",
  "age": "od 2 do 5 lat",
  "schedule": [{"day": "sb", "start": "10:00", "end": "10:45"}],
  "schedule_text": "Terminy w planie zajęć na stronie organizatora",
  "city": "Rybnik",
  "venue": "Kreatywne Dzieci",
  "address": "ul. Grunwaldzka 46",
  "categories": ["Edukacja"],
  "price": "od 40 zł",
  "description": "Krótki opis.",
  "signup_url": "https://...",
  "note": "Dane wpisane ręcznie. Sprawdź aktualność u organizatora."
}
```

Dni to `pn`, `wt`, `sr`, `cz`, `pt`, `sb`, `nd`. Wpisy ręczne są na stronie oznaczone, że trzeba sprawdzić aktualność u organizatora. Startowe wpisy powstały z publicznych opisów, katalogu klubów MOSiR i zrzutów ekranu. Dzień bez godziny też jest dozwolony: `{"day": "sr"}`. Wiek zapisujesz słowami, np. `od 9 miesięcy do 3 lat`, `5-7 lat`, `od 5 lat`.

## Zakładka „Półkolonie”

Półkolonie mają osobną zakładkę, bo wybiera się je inaczej niż zajęcia: po tygodniu turnusu, wieku i cenie za cały turnus. Pokazuje się dopiero, gdy w `courses.json` jest choć jedna półkolonia z przyszłym terminem. Wiek dziecka jest wspólny z zakładką „Zajęcia”: wpisujesz go raz i obie zakładki go pamiętają. Przyciski z tygodniami (np. „18–22 sty”) odpowiadają na pytanie „który tydzień mam wolny”, a pole „Cena do … zł za turnus” zawęża listę do tych, które mieszczą się w budżecie. Półkolonie bez ogłoszonych jeszcze turnusów (np. MOSiR) są w osobnej grupie „Turnusy do sprawdzenia”. Adres: `#tab=polkolonie&lata=6&cena=800&tyg=2027-01-18_2027-01-22`.

Półkolonia ma `"kind": "półkolonie"` i listę turnusów. Każdy turnus może mieć własny wiek i cenę (np. u Bricks 4 Kidz każdy tydzień to inny temat dla innej grupy, a Twój Robot ma trzy grupy w tym samym tygodniu):

```json
{
  "title": "Półkolonie robotyczne",
  "kind": "półkolonie",
  "provider": "Bricks 4 Kidz Rybnik",
  "url": "https://bricks4kidz.pl/rybnik/nasze-aktywnosci/polkolonie/",
  "age": "od 5 do 11 lat",
  "price": "870 zł za turnus",
  "schedule_text": "Opieka 7:00–17:00",
  "turns": [
    {"start": "2027-01-18", "end": "2027-01-22", "label": "Robotyka dla Juniora", "age": "od 5 do 7 lat"},
    {"start": "2027-01-25", "end": "2027-01-29", "label": "Młody Robotyk", "age": "od 7 do 11 lat"}
  ]
}
```

Gdy organizator nie podał jeszcze turnusów, wpisz tylko `"starts"` i `"ends"` (ramy ferii, np. `2027-01-18` do `2027-01-31`). Półkolonie ze Strefy Zajęć (np. w DK Boguszowice) mają tam tylko datę pierwszego turnusu, więc wpis ręczny z tym samym tytułem i organizatorem je uzupełnia: program łączy je w jedną półkolonię i bierze turnusy z wpisu ręcznego, a opis z serwisu zapisów. Przeszłe turnusy znikają ze strony same.

Stan na 19.12.2026 (ferie zimowe 2027 w woj. śląskim trwają od 18 do 31 stycznia): DK Boguszowice (2 turnusy, 690 zł), MOK Radlin „Zima w kolorach” (450 zł), Bricks 4 Kidz (2 turnusy, 870 zł), Twój Robot (1 turnus, 3 grupy wiekowe), MOSiR na Yntce i Bushido (bez terminów). Wakacji 2027 jeszcze nikt nie ogłosił.

## Zakładka „Urodzinki”

Miejsca na urodziny dla dzieci z cennikiem. Cenniki urodzin rzadko mają czytelny format (często to obrazek albo tekst z wyjątkami), więc dane są wpisane ręcznie w `data/birthdays.json`, a `scraper/birthdays.py` sprawdza je przy każdym uruchomieniu i kopiuje do `site/birthdays.json`. Zakładka pokazuje się tylko wtedy, gdy ten plik istnieje i ma choć jedno miejsce. Literówka w pliku nie zatrzyma reszty strony: scraper wypisze ostrzeżenie i pominie urodziny, a testy (`tests/test_birthdays.py`) nie przepuszczą takiej zmiany.

Strona liczy **koszt całej imprezy** dla podanej liczby dzieci razem z solenizantem (bez wpisu: dla 10). Wiek solenizanta jest wspólny z zakładkami „Zajęcia” i „Półkolonie”. Pakiet liczony za dziecko mnoży cenę przez liczbę dzieci (z minimum miejsca), a pakiet liczony za grupę dolicza dopłatę za każdą osobę ponad liczbę w cenie. Pakiet, który nie przyjmie tylu dzieci (np. Bombon do 15), jest pomijany, a licznik mówi, ile miejsc odpadło. Pole „Budżet do … zł” dotyczy kosztu całości. Miejsca bez cennika są w osobnej grupie „Bez cennika w sieci”, żeby niczego nie zgubić. Wiek zapisany jako zalecenie (`"age_soft": true`, np. Bombon „od 7 lat”) nie wyklucza dziecka o mniej niż 2 lata młodszego, tylko oznacza je ostrzeżeniem. Adres: `#tab=urodzinki&lata=8&dzieci=12&budzet=700&rodzaj=Warsztaty`.

Wpis miejsca (wiek w miesiącach, granice włącznie):

```json
{
  "id": "dzungla",
  "name": "Dżungla",
  "kind": "Sala zabaw",
  "address": "ul. Chrobrego 6",
  "city": "Rybnik",
  "age_min": 12, "age_max": 143, "age_label": "ok. 1–11 lat",
  "min_kids": 6,
  "url": "https://dzungla.com.pl/urodziny-rybnik/",
  "packages": [
    {"name": "Tropikalna Dżungla", "unit": "dziecko", "price": 48, "price_text": "48 zł za dziecko"}
  ],
  "sources": [{"label": "Dżungla: urodziny", "url": "https://dzungla.com.pl/urodziny-rybnik/"}],
  "checked": "2026-12-19"
}
```

Pakiet z `"unit": "grupa"` wymaga `covers` (ile osób jest w cenie) i `extra` (dopłata za kolejną osobę). Jeśli cena zależy od dnia (np. `price_alt` na piątek i sobotę), podaj też `base_label`, `alt_label` i `extra_alt`. Każda liczba z cennika musi występować w `price_text`, bo to jest zabezpieczenie przed pomyłką w cenie. Miejsce bez `packages` to trop bez cennika i musi mieć `note`, co trzeba sprawdzić. `checked` to data, kiedy ceny przepisano ze strony, i strona ją pokazuje przy każdym wpisie. Strony z ofertami są w rejestrze źródeł z obserwacją, więc strażnik zgłosi, że cennik mógł się zmienić.

## Źródła, które sprawdziliśmy, i cotygodniowy strażnik

Wszystkie sprawdzone źródła są zapisane w `data/sources_registry.json`, a czytelna wersja jest w **`ZRODLA.md`** (składa ją `python tools/render_registry.py`). Każde ma status: pobierane automatycznie, wpisane ręcznie, da się zautomatyzować (jeszcze nie napisane), zamknięte dla programów (Biletyna, kupbilecik, Instagram), tylko obrazki albo posty (Klub Rodzica, Masterworks, BazaLab), nie znaleziono (piłka nożna dla dzieci) lub odłożone. Nowe źródło dopisujesz do JSON-a, a potem odświeżasz `ZRODLA.md`.

**Strażnik** (`tools/watch_sources.py`, workflow `.github/workflows/watch-sources.yml`) działa raz w tygodniu, w poniedziałek rano. Dla każdego źródła ręcznego, które ma pole `watch`, pobiera stronę (grzecznie, z nagłówkiem User-Agent) i porównuje z poprzednim tygodniem. Zgłasza w zakładce **Issues** na GitHubie:

- zmienione strony, razem z nowymi liniami tekstu (np. nowy cennik, nowy termin),
- nowe pliki PDF (np. plan zajęć na nowy semestr),
- zmienione obrazki, gdy w `watch` jest adres pliku graficznego (np. plakat z cennikiem urodzin Magmy). Strażnik porównuje wtedy skrót całego pliku, bo tekstu na nim nie przeczyta,
- strony, których grafik zmienił się w zwykły tekst (godziny i dni tygodnia), bo wtedy da się napisać źródło automatyczne,
- strony, które przestały odpowiadać albo znów odpowiadają.

Zapamiętuje tylko skróty tekstu w `data/watch_state.json`, a nie cudzą treść. Jeśli nic się nie zmieniło, zgłoszenia nie ma. Pierwsze uruchomienie zgłosi „pierwszy pomiar” wszystkich stron. Strażnik nie obchodzi zabezpieczeń: strona, która odmawia, jest zgłaszana jako niedostępna. Przycisk „Run workflow” w zakładce Actions uruchamia go od ręki. To nie zastępuje automatycznych źródeł, tylko pilnuje tych, które musimy wpisywać ręcznie.

## Dodawanie nowego źródła

- **Strona na WordPressie z wtyczką „The Events Calendar”** (sprawdź, czy działa `adres/wp-json/tribe/events/v1/events`): dopisz jeden `TribeSource(...)` w `scraper/sources/__init__.py`.
- **Inna strona**: skopiuj `scraper/sources/mok_radlin.py` jako wzór (funkcja `parse_*` czysta, klasa `fetch`), zapisz próbkę HTML w `tests/fixtures/` i dopisz test.

## Ważne

- Parsery powstały na podstawie prawdziwych stron oglądanych w grudniu 2026, ale pierwsze prawdziwe uruchomienie jest dopiero w GitHub Actions. Jeśli któreś źródło pokaże błąd, szczegóły są w logu.
- Parser Strefy Zajęć jest sprawdzony na odtworzonych fragmentach stron (z opisu struktury), a nie na pobranym HTML. Jeśli po pierwszym uruchomieniu zakładka „Zajęcia” ma tylko wpisy ręczne, to jest pierwsze miejsce do poprawki. Błąd tego źródła nie zatrzymuje wydarzeń, zajęcia wracają wtedy z zapisanej kopii.
- Program wysyła kilka zapytań dziennie i przedstawia się w nagłówku User-Agent. Nie zwiększaj częstotliwości.
- Opisy i obrazki należą do organizatorów. Strona pokazuje skrót i linkuje do źródła.

## Zakładka „Miejsca”

Atrakcje na wycieczki z dziećmi (parki linowe, zoo, baseny i kąpieliska, kopalnie i nauka, muzea, szlaki, parki rozrywki) na mapie i na liście. Lista jest dobrana ręcznie w `data/places.json`, a nie wzięta z map Google, bo tam jako atrakcja bywa wpisany nawet głaz. Współrzędne, adresy, godziny i wiek pochodzą z oficjalnego przewodnika Śląskiej Organizacji Turystycznej (slaskie.travel): pinezka stoi tam, gdzie prowadzi „wskazówki dojazdu” na stronie obiektu. Ceny celowo nie są przepisywane, bo się zmieniają, a przy każdym miejscu jest link do strony obiektu.

`scraper/places.py` sprawdza plik przy każdym uruchomieniu (rodzaj z listy, współrzędne w okolicy Rybnika, źródło i data sprawdzenia, brak powtórzeń), liczy odległość w linii prostej od Rybnika i zapisuje `site/places.json`. Literówka w pliku nie zatrzyma reszty strony, a `tests/test_places.py` jej nie przepuści. Żeby dodać miejsce, dopisz wpis w `data/places.json` ze współrzędnymi ze strony obiektu (nie zgadujemy ich) i uruchom testy.

Strona rysuje mapę biblioteką Leaflet (skopiowana do `site/vendor/leaflet`, licencja BSD-2) na kafelkach OpenStreetMap, ładowaną dopiero po wejściu w zakładkę. Przycisk „Zapisz w Google Maps” pobiera widoczne miejsca jako plik KML (jedna warstwa na rodzaj) albo CSV, który w przeglądarce na komputerze wczytuje się do własnej mapy na mymaps.google.com. Programowo nie zapisujemy niczego na koncie Google.
