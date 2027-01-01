# Źródła, które sprawdziliśmy

Stan na 2027-01-01. Plik jest składany z `data/sources_registry.json` (`python tools/render_registry.py`), więc nowe źródło dopisuj w JSON-ie, a nie tutaj.

Co znaczą statusy:

- **Pobierane automatycznie**
- **Wpisane ręcznie (strażnik pilnuje zmian)**
- **Da się zautomatyzować, jeszcze nie napisane**
- **Tylko obrazki albo posty społecznościowe**
- **Zamknięte dla programów, nie obchodzimy**
- **Nie znaleziono publicznego źródła**
- **Odłożone (poza zakresem albo mało warte)**

Strony ze znakiem „obserwujemy” sprawdza raz w tygodniu `tools/watch_sources.py` (workflow `watch-sources.yml`). Gdy coś się zmieni, powstaje zgłoszenie w zakładce Issues na GitHubie.

## Wydarzenia (35)

### Pobierane automatycznie (14)

- **Kalendarz miasta Rybnik (rybnik.eu)**. Plik JSON kalendarza miejskiego, scraper/sources/rybnik_eu.py.
  Największe źródło, ale według Ciebie brakuje w nim wielu rzeczy, więc reszta źródeł go uzupełnia.
  https://www.rybnik.eu/czas-wolny/kalendarz-wydarzen
- **Dom Kultury Chwałowice**. Własny parser strony, scraper/sources/dk_chwalowice.py.
  https://www.dkchwalowice.pl/repertuar.html
- **Dom Kultury Boguszowice**. API wtyczki The Events Calendar (WordPress), scraper/sources/tribe.py.
  https://dkboguszowice.pl/wydarzenia/
- **Miejska Biblioteka Publiczna w Rybniku**. Parser kalendarza biblioteki, scraper/sources/biblioteka.py.
  https://www.biblioteka.rybnik.pl/wydarzenia/
- **Teatr Ziemi Rybnickiej**. Parser repertuaru, scraper/sources/teatr_ziemi.py.
  Strona teatru jest dużo wcześniejsza niż Gazeta Rybnicka i portale biletowe: 19.12.2026 listuje 40 wydarzeń aż do 22.04.2027 (ok. 4 miesięcy naprzód). eBilet dokłada z tego tylko koncert Soyki 24.01.2027.
  https://www.teatrziemirybnickiej.pl/wydarzenia
- **Miejski Ośrodek Kultury w Radlinie**. Parser harmonogramu wydarzeń, scraper/sources/mok_radlin.py.
  https://mok.radlin.pl/wydarzenia-harmonogram.html
- **Galeria Rzeczna (Wodzisław, Rybnik)**. Parser strony wydarzeń, scraper/sources/galeria_rzeczna.py.
  https://galeriarzeczna.pl
- **Kopalnia Ignacy (Niewiadom)**. Parser strony wydarzeń: mapa strony (sitemap) → strony ostatnich wydarzeń, scraper/sources/kopalnia_ignacy.py. Sprawdzone 19.12.2026 na żywej stronie: nagłówki z datą (zakres dni, godziny, „Półkolonie”) pasują do parsera.  Obserwujemy.
  Półkolonie „Ferie na Ignacym” (18–22.01.2027, 550 zł, 6–14 lat, zapisy w kasie 4.01 od 8:00) są dodatkowo wpisane ręcznie do zakładki Półkolonie, bo parser wydarzeń nie ma wieku ani ceny w osobnych polach.
  https://www.kopalniaignacy.pl/wydarzenia/
- **Edukatorium Juliusz (Rybnik, ul. Klasztorna 11)**. Parser listy „Aktualności” na stronie edukatorium i podstron wydarzeń (opis, wiek, czas trwania, cena, zapisy), scraper/sources/juliusz.py. Pozycje bez daty (np. „Pamięć Juliusza”) są pomijane, pusta lista („No news.”) jest normalna.  Obserwujemy.
  Układ HTML znam z widoku strony 19.12.2026, surowego kodu nie widziałam (z mojego środowiska strona jest niedostępna), więc parser jest tolerancyjny, a pierwsze uruchomienie w Actions pokaże, czy czyta prawdziwe znaczniki. Część wydarzeń Juliusza i tak jest w kalendarzu miasta (rybnik.eu), więc możliwe są duplikaty, które program łączy. Ferie 2027 „Ludzka dłoń w małym palcu” (19–29.01, 9:00–13:00, 6–12 lat, 25 zł) to zajęcia dla grup zorganizowanych, zapisy tel./SMS 797 356 147.
  https://www.juliusz.eu/news/wydarzenia
- **Gazeta Rybnicka, wiadomości (rybnicka.eu): imprezy centrów handlowych, firm i stowarzyszeń**. scraper/sources/rybnicka_news.py czyta kanał RSS (/rss, około 11 ostatnich artykułów) oraz pierwszą stronę działów „Biznes” i „Kultura i rozrywka”. Z artykułu bierze datę (tytuł albo początek tekstu), godziny i miejsce (na razie Park Handlowy S1 i Focus Park), a bierze go tylko wtedy, gdy brzmi jak zaproszenie i ma datę w przyszłości. Pomija instytucje, które mają własne źródło (Ignacy, Teatr Ziemi, domy kultury, biblioteka, Juliusz, Galeria Rzeczna, muzeum).  Obserwujemy.
  Powstało 19.12.2026 po evencie świątecznym w Parku Handlowym S1 (ul. Żorska 2, 19.12, 12:00–18:00), który był tylko sponsorowanym artykułem w dziale Biznes, opublikowanym 10.12. To zgadywanie z tekstu, więc wydarzenia mają adnotację „sprawdź datę i godzinę w źródle” i najniższy priorytet. Może przepuścić zwykłą wiadomość z datą albo ominąć artykuł bez daty w tytule i na początku. Kanał RSS ma tylko kilkanaście ostatnich pozycji, więc starsze artykuły łapią tylko listy działów. Układ artykułów znam z widoku strony, nie z surowego HTML, więc pierwsze uruchomienie w Actions pokaże, czy czyta je dobrze. Kolejne takie miejsca: strony i profile centrów handlowych (Park Handlowy S1, Focus Park, Rybnik Plaza), jeśli mają czytelny kalendarz.
  https://www.rybnicka.eu/rss
  https://www.rybnicka.eu/aktualnosci/biznes
- **Dowolny kalendarz iCal (data/ical_sources.json)**. Dopisujesz adres .ics w pliku, program czyta go sam, scraper/sources/ical.py.
  Dobre dla organizatorów, którzy mają kalendarz Google albo .ics.
- **Facebook: „Nadchodzące wydarzenia” (prywatny kanał iCal)**. Tajny adres kanału iCal z Twojego konta w sekrecie FB_ICAL_URL. Pokazuje wydarzenia, którymi jesteś zainteresowana albo na które idziesz. Adres nie trafia do repozytorium.
  Facebooka nie czytamy w żaden inny sposób: wymaga logowania i zabrania tego regulamin.
- **Focus Park Rybnik (centrum handlowe, ul. Bolesława Chrobrego 1)**. scraper/sources/focus_park.py czyta listę „Najnowsze wydarzenia” na focuspark.pl/wydarzenia/ (kafelek: tytuł, data „20.12.2026 r.” albo zakres „13-20.12.2026 r.”), a potem stronę każdego przyszłego wydarzenia: pełny tytuł, zakres dat, godzinę koncertu, wstęp wolny, obrazek. Reklamy centrum (loterie, aplikacja, karta podarunkowa, wyprzedaże, godziny otwarcia) pomija.  Obserwujemy.
  Znalezione 19.12.2026 po tym, jak S1 pokazał, że centra handlowe mają imprezy poza kalendarzami miejskimi. Na liście jest ok. 118 kafelków od 2022 roku, ale tylko przyszłe są pobierane. Przy kiermaszu „Prezenty & Kolędy” (18–20.12.2026) lista pokazuje tylko 20.12, a zakres 18–20 jest w treści strony, więc parser sprawdza oba. Strona nie ma kanału RSS ani numerów stron (przycisk „ZOBACZ POZOSTAŁE”), więc czytamy tylko pierwszą porcję, na której są najnowsze wpisy. Układ znam z widoku strony, nie z surowego HTML-a, więc pierwsze uruchomienie w Actions pokaże, czy czyta prawdziwe znaczniki. Wpisy w /aktualnosci-rybniczanie/ to artykuły o browarze, nie wydarzenia, i są pomijane.
  https://focuspark.pl/wydarzenia/
- **Miejski Ośrodek Kultury w Żorach**. Parser harmonogramu wydarzeń (ten sam system co MOK Radlin), scraper/sources/mok_zory.py. Czyta ok. 4 tygodni do przodu. Wpisy powtarzające się w 3 różnych dniach uważa za zajęcia stałe: dla dzieci trafiają do zakładki Zajęcia, dla dorosłych są pomijane, wydarzenia jednorazowe i koncerty idą na listę wydarzeń.  Obserwujemy.
  Kalendarz ma ok. 1500 wpisów (głównie zajęcia stałe). Parser napisany na podstawie widoku strony, nie surowego HTML, więc pierwszy przebieg na GitHubie jest prawdziwym testem (liczba w stopce przy „Miejski Ośrodek Kultury w Żorach”). Miejsce wydarzenia jest tylko na podstronie, więc na razie jest podany sam MOK.
  https://mok.zory.pl/wydarzenia-harmonogram.html

### Wpisane ręcznie (strażnik pilnuje zmian) (2)

- **Wydarzenia dopisane ręcznie (data/manual.json, formularz w GitHubie)**. Wpis w pliku albo zgłoszenie z formularza w GitHub Issues, tools/add_from_issue.py.
  Na razie są tu dwa koncerty jubileuszowe Przygody (7 i 9 stycznia 2027).
- **Dom Kultury Niedobczyce**. Strona to same aktualności, daty wydarzeń są tylko w treści wpisów, więc nie da się ich wiarygodnie wyciągnąć.
  Pojedyncze wydarzenia dopisujemy ręcznie.

### Da się zautomatyzować, jeszcze nie napisane (8)

- **Gazeta Rybnicka: miesięczny dodatek „Kulturalny <miesiąc>” (PDF)**. Miesięczna lista wydarzeń w PDF-ie. Można pobierać plik i czytać tekst, ale potrzebny jest stały adres pliku i próbka PDF-a, żeby napisać parser.
  To był Twój pierwszy trop na „czego nie mamy”. Wydaje ją Teatr Ziemi Rybnickiej, a pliki leżą w rybnik.eu/fileadmin/user_files/gazeta-rybnicka/<rok>/Gazeta_Rybnicka_<rok>_nr_<n>_<numer>_.pdf (styczeń 2026 to nr 1/653, więc styczeń 2027 to pewnie 1/665, ale nazwy bywają nieregularne). Opóźnienie jest po stronie wydawcy: parser wciągnąłby wydarzenia w dniu publikacji, ale nie wcześniej. Daty w repertuarze teatru i na stronach organizatorów są zwykle wcześniejsze.
- **goout.net (Kulturalny Club w Rynku)**. Program ładuje się skryptem po otwarciu strony. Potrzebna byłaby przeglądarka w Actions (Playwright) albo kontakt z klubem.
  https://goout.net
- **Muzeum w Rybniku**. Strona główna muzeum.rybnik.pl ma kafelki z warsztatami i datami, każdy z własną podstroną. 19.12.2026 widać terminy do 27.01.2027 (ok. miesiąc naprzód). Brak kalendarza, RSS i iCal, więc potrzebny parser strony głównej i podstron.  Obserwujemy.
  Na przykład „Dziennik przygód” (warsztaty, 18–20 i 25–27.01.2027, godz. 9:30 i 12:00). Cena i wiek nie sprawdzone.
  https://muzeum.rybnik.pl/
  https://www.muzeum.rybnik.pl/wystawy-czasowe
- **Domy kultury w Wodzisławiu, Czerwionce-Leszczynach, Rydułtowach i Pszowie**. Nie sprawdzone. Jeśli mają kalendarz na WordPressie (/wp-json/tribe/events/v1/events), to wystarczy jedna linijka w scraper/sources/__init__.py.
- **MOSiR Rybnik: Kalendarz wydarzeń (biegi, Kamień Extreme, Dzieciniada, Rynek Basket)**. mosir.rybnik.pl/kalendarz to lista kafelków, każdy prowadzi do podstrony /kalendarz/wydarzenie/<nazwa>. Daty są dopiero na podstronach (np. Półmaraton Księżycowy 19.06.2027, zapisy do 11.06.2027), więc to najwcześniejsze źródło z całej listy: pół roku naprzód. Brak iCal i RSS.  Obserwujemy.
  Parser: lista kafelków, potem podstrony, z których czytamy datę. Godzin i miejsc często brak.
  https://mosir.rybnik.pl/kalendarz
  https://mosir.rybnik.pl/imprezy/rybnicki-polmaraton-ksiezycowy/edycja-2027
- **Kalendarz miasta Żory (zory.pl)**. Ten sam plik JSON co rybnik.eu (https://www.zory.pl/json), ale w grudniu 2026 zawierał głównie miesięczne zestawienia („Grudzień pełen atrakcji…”), a nie pojedyncze wydarzenia.
  Warto podpiąć do dużych imprez (jarmarki, Przystanek Żory, Twinpigs), gdy parser MOK będzie działał.
  https://www.zory.pl/czas-wolny/kalendarz-wydarzen
- **Muzeum Miejskie w Żorach**. Strona muzeum publikuje miesięczny folder „MuzeoINFO” w PDF i zajęcia dla przedszkoli i szkół w plikach .docx.
  Do sprawdzenia, czy jest lista wydarzeń w HTML.
  https://muzeum.zory.pl/
- **MOSiR Żory**. Miesięczny harmonogram wydarzeń sportowych („MOSiR – harmonogram wydarzeń”) pojawia się w kalendarzu miasta Żory.
  Do sprawdzenia: basen, lodowisko, zajęcia dla dzieci.
  https://www.zory.pl/czas-wolny/kalendarz-wydarzen

### Tylko obrazki albo posty społecznościowe (1)

- **BazaLab (Przesypywanki)**. Mają tylko profil społecznościowy. Wydarzenia pojawiają się jako posty na Facebooku, które nie dają się czytać automatycznie.
  Mają tylko profil społecznościowy. Styczeń 2027 (Przesypywanki 5.01 o 11:00 i/lub 17:30 oraz 28.01 o 17:30, Klub Rodzica 11 i 25.01) wpisany ręcznie ze zdjęcia grafiku, które przesłała użytkowniczka 31.12.2026. Każdy kolejny miesiąc wymaga nowego zdjęcia. Oznaczenie ich wydarzeń na Facebooku jako „Interesuje mnie” wpuści do kanału iCal tylko te, które mają osobne wydarzenie, a nie grafik w postaci obrazka.

### Zamknięte dla programów, nie obchodzimy (4)

- **Biletyna**. Weryfikacja antybotowa Cloudflare. Obchodzenia zabezpieczeń nie robimy.
  Wydarzenia stąd bierzemy od organizatorów (teatr, galeria, domy kultury).
  https://biletyna.pl
- **kupbilecik.pl**. Odrzuca zapytania programów komunikatem „Too Many Requests”.
  Jak wyżej: bierzemy od organizatorów.
  https://www.kupbilecik.pl
- **Instagram**. Wymaga logowania, a regulamin zabrania pobierania programem.
- **Rybnik Plaza (centrum handlowe Klépierre, ul. Raciborska 16)**. Narzędzie, którym czytam strony, odmówiło wejścia na rybnikplaza.pl (zakaz dla robotów w robots.txt), więc nie czytamy jej automatycznie i nie obchodzimy zakazu.
  Strona globalna Klépierre ma tylko opis centrum, bez kalendarza imprez. Imprezy Plazy może łapać źródło „Gazeta Rybnicka, wiadomości”, o ile pojawi się artykuł z datą. Do sprawdzenia, czy centrum ma profil z kalendarzem na Facebooku (wtedy sprawdzi go iCal „Interesuje mnie”).
  https://www.rybnikplaza.pl/
  https://www.klepierre.com/en/centres/rybnik-plaza/

### Nie znaleziono publicznego źródła (2)

- **Fundacja Elektrowni Rybnik (Exoticarium, Terra Aqua)**. Organizator sprzedaje bilety tylko przez portale biletowe, własnego kalendarza nie znalazłem.
  eBilet pokazuje tu dziś jedno wydarzenie: Festiwal Ezoteryki i Rozwoju Osobistego EzoFest, 17.01.2027, 10:00 (organizator Invest Expo). Pozostałe terminy dopisujemy ręcznie, gdy je zobaczysz.
  https://www.ebilet.pl/miejsce/fundacja-elektrowni-rybnik
- **Park Handlowy S1 Rybnik (ul. Żorska 2)**. Nie znalazłam oficjalnej strony ani kalendarza tego parku handlowego (wyszukiwarka pokazuje S1 z Dąbrowy Górniczej). Jedyny ślad to artykuł sponsorowany w Gazecie Rybnickiej, który łapie źródło „Gazeta Rybnicka, wiadomości”.
  Event świąteczny 19.12.2026 (12:00–18:00, konkurs 100 choinek, fotobudka ze Świętym Mikołajem) był ogłoszony tylko tym artykułem z 10.12. Jeśli park ma profil na Facebooku, najlepiej go dodać do kanału iCal „Interesuje mnie”.
  https://www.rybnicka.eu/aktualnosci/biznes

### Odłożone (poza zakresem albo mało warte) (4)

- **eBilet (strony miejsc w Rybniku)**. Strony miejsc (ebilet.pl/miejsce/<nazwa>) mają czytelną listę: dzień tygodnia, data, godzina, organizator, tytuł, „Miasto, miejsce”, link do biletów. Da się to sparsować, ale dziś nic by nam nie dodało.
  Teatr: to samo co ze strony teatru (poza Soyką 24.01.2027). Stadion Miejski, Hala Widowiskowo-Sportowa, Szepty Klub, PUB Powstańcza i DK Chwałowice pokazują „brak wydarzeń”. Jedyny dodatek to Fundacja Elektrowni (EzoFest 17.01.2027). Wrócimy do tego, gdy któreś z tych miejsc zacznie sprzedawać bilety tam, a nie u siebie.
  https://www.ebilet.pl/miejsce/teatr-ziemi-rybnickiej
  https://www.ebilet.pl/miasto/rybnik
- **MOK Jastrzębie-Zdrój i MOK Żory**. Własne systemy, daty zapisane słownie bez roku, wydarzenia pomieszane z zajęciami stałymi. Poza Rybnikiem.
  Wrócimy, jeśli „okolice” mają sięgać aż tam.
- **Państwowa Szkoła Muzyczna w Rybniku (koncerty uczniów)**. gov.pl/web/psmrybnik ma zakładkę „Kalendarz wydarzeń” i podstrony koncertów z przyciskiem „Dodaj do kalendarza”, wstęp zwykle wolny. W kopii strony z 31.10.2026 kalendarz był pusty, więc nie wiem, jak daleko naprzód publikują.  Obserwujemy.
  Gdy kalendarz się zapełni, dopiszemy parser (strony gov.pl mają jednolity układ).
  https://www.gov.pl/web/psmrybnik/kalendarz-wydarzen
- **slaskie.travel (regionalny system wydarzeń Śląskiej Organizacji Turystycznej)**. Wpisy dodają ręcznie organizatorzy (m.in. „halo! Rybnik”). W wyszukiwarce widziałem tylko stare wpisy z 2021 roku, bieżącej listy nie znalazłem.
  https://slaskie.travel

## Zajęcia stałe (27)

### Pobierane automatycznie (4)

- **Strefa Zajęć (zapisy w domach kultury)**. Parser listy i stron zajęć, scraper/sources/strefa_zajec.py. Obejmuje DK Boguszowice, Chwałowice, Niedobczyce, Niewiadom, ICK, Teatr Ziemi (w tym zajęcia w Harcówce), MOK Radlin i Pszów, Rydułtowy, Wodzisław, Kornowac. Dni i godziny czyta z opisu, a gdy tam ich nie ma, z tabeli „Lekcje” na stronie zajęć (najbliższe 12 tygodni, bez pojedynczych odstępstw).  Obserwujemy.
  Na żywo 19.12.2026: DK Boguszowice 22 pozycje, DK Chwałowice 29, Teatr Ziemi 11 (organizator nr 648). Podgląd strony pokazuje tylko próbkę z zapisanych stron, pełny komplet pojawi się po pierwszym uruchomieniu w Actions. Parser sprawdzony na odtworzonych fragmentach stron, nie na surowym HTML, więc to uruchomienie jest prawdziwym testem. Zajęcia bez daty końca, sprzed ponad 120 dni i bez żadnej przyszłej lekcji są pomijane jako zeszły sezon.
  https://strefazajec.pl
- **Pływanie: Lionki (Elektrownia Rybnik i pływalnia Akwarium)**. Harmonogram ładuje skrypt systemu ActiveNow, więc czyta go przeglądarka bez ekranu w GitHub Actions (scraper/render_fetch.py, raz na ok. 20 godzin). Z tekstu strony parser wyciąga dni, godziny, mały i duży basen oraz terminy kursów, a cenę i wiek wpisy biorą z data/courses.json. Gdy pobranie się nie uda, zostaje ostatni dobry tekst (data/raw/rendered/lionki.txt).  Obserwujemy.
  Pierwszy tekst wklejony ręcznie 19.12.2026, parser sprawdzony na nim i na stronach testowych z widżetem ładowanym skryptem i w ramce. Dopiero pierwsze uruchomienie w GitHub Actions pokaże, czy strona Lionków wpuszcza przeglądarkę. W logu będzie wtedy ostrzeżenie i zostaną dane z 19.12. Ceny, wiek i nazwy grup (SIMBY, 9-24 m.ż., od 3 r.ż.) są z tekstu strony, więc nowa nazwa grupy trafi do zwykłych zajęć, dopóki nie dopiszę jej rodzaju w activenow.classify.
  https://lionki-rybnik.pl/nauka-plywania/
- **Pływanie: Szkoła Pływania Misiek (pływalnia Yntka)**. Terminarz zapisów ładuje skrypt ActiveNow, więc czyta go przeglądarka bez ekranu (scraper/render_fetch.py). Widżet pokazuje dni, godziny i nazwy grup, bez dat kursów. Karty stoją pod nagłówkami dni, a kursy 2 razy w tygodniu powtarzają się pod każdym z nich, więc parser bierze z karty tylko termin z danego dnia. Cena (43 zł dla dzieci, 50 zł dla dorosłych za 45 min) i wiek (dzieci od 6 lat) są z podstrony kursów.  Obserwujemy.
  Widżet ładuje się w tej samej stronie po kilku sekundach, sprawdziłem to w przeglądarce w chmurze 19.12.2026. Widżet nie rozdziela grup dla dzieci i dorosłych (filtry: poziom, prowadzący, dzień), a pływalnię Yntka podaje MOSiR, nie szkoła. Zapisany tekst odtworzyłem z drzewa dostępności przeglądarki, więc dopiero pierwsze pobranie w Actions da prawdziwy tekst strony.
  https://szkolamisiek.pl/kursy-plywania/
- **Pływanie: Duda Sport (Yntka, Elektrownia, Boguszowice)**. Zapisy ma w ActiveNow pod własnym adresem (link jest na stronie w zakładce Kontakt). Karty nie podają miejsca, tylko filtr „Miejsce”, więc przeglądarka bez ekranu w GitHub Actions czyta stronę osobno dla Yntki, Elektrowni i Boguszowic (scraper/render_fetch.py, pole filter w data/rendered_pages.json). Z kart parser bierze dni, godziny, daty kursów i ceny („900 zł za całość”). Wiek i opisy są wpisane ręcznie, bo system zapisów podaje go tylko w nazwach grup.  Obserwujemy.
  Odczytane na żywo 19.12.2026 w przeglądarce w chmurze: 17 kursów w Rybniku (Yntka 9, Elektrownia 6, Boguszowice 2), reszta to Tychy i Katowice. Zapisany tekst odtworzyłem z drzewa dostępności przeglądarki, więc dopiero pierwsze pobranie w Actions da prawdziwy tekst. Nowa grupa w systemie zapisów, której nie ma jeszcze w data/courses.json, pojawi się w logu Actions jako ::notice::. Dla grup bez podanego wieku (nauka i doskonalenie) trzeba dzwonić. Pierwszy ślad Duda Sport w Rybniku: regulamin kursów z 2024 r. wskazuje pływalnię Fundacji Elektrowni Rybnik.
  https://zapisy.activenow.pl/dudasport/
  https://dudasport.com.pl/kontakt

### Wpisane ręcznie (strażnik pilnuje zmian) (15)

- **Kreatywne Dzieci (Grunwaldzka 46)**. Strona planu to grafika z tytułem „Plan zajęć 2025/2026”. Godziny wzięłam z listy „Zapisz się na zajęcia” na ich stronie (widok z wyszukiwarki, bez wpisanego sezonu), więc mogą być sprzed roku. Sama strona nie otwiera się moim narzędziom ani przeglądarce w chmurze.  Obserwujemy.
  To Twój wzorcowy przykład źródła. Wpisane: Sensoplastyka, Wesołe Nutki, Tęczowa Kraina, Mały Artysta, Ręką wyczarowane, Kodowanie na Dywanie, Dzieciaki na 5!, Kreatywne Gry i Zabawy. Brak dni dla Kreatywnych Rączek. Po pierwszym uruchomieniu w Actions sprawdzimy, czy listę da się czytać automatem.
  https://kd-kreatywnedzieci.pl/plan-zajec/
- **MAMINKA (ul. Wysoka 15/17)**. Oferta jest na serwisie maluchy.pl, który nie dał się otworzyć. Zajęcia wpisane ręcznie.  Obserwujemy.
  https://maluchy.pl
- **Formini (ul. Chrobrego 25A)**. Strona formini.eu zwraca błąd serwera (500) także w przeglądarce w chmurze. Z wyszukiwarki mam ofertę Dance4Kids, wiek grup i cennik (CENNIK.pdf). Grafik jest plikiem z salami zieloną, żółtą i niebieską, którego nie udało się odczytać, więc dni i godzin nadal nie znam.  Obserwujemy.
  https://formini.eu
- **Dance4Kids (Okruszki, Maluszki, Mini Latino)**. Wpisane ręcznie z oferty: wiek grup i cena od 65 zł miesięcznie (cennik podstawowy). Dni i godzin brak, bo grafik jest plikiem, którego nie udało się odczytać. Opis oferty ma nagłówek „Oferta 2024/25”, więc wymaga potwierdzenia u organizatora.
  https://formini.eu
- **Judo: KS Polonia Rybnik**. Strona judorybnik.pl nie otwiera się moim narzędziom ani przeglądarce w chmurze, ale jej treść widać w wyszukiwarce. Wpisane: lokalizacje (pawilon judo, ZS nr 3, SP 22, SP 36), godziny sekretariatu pn–pt 16:00–19:30, nabór od 5 lat przez cały rok. Godzin treningów grup nie udało się odczytać.  Obserwujemy.
  Klub ma też półkolonie (zimowe i letnie) oraz obozy. Członkowie pływają bezpłatnie w soboty o 14:00.
  https://judorybnik.pl
- **Szachy: Miejski Klub Szachowy i KS Zefir**. Mają tylko wpisy w katalogu klubów MOSiR (bez wieku uczestników).  Obserwujemy.
  https://mosir.rybnik.pl/aktywny-rybnik/sport-i-rekreacja/dyscypliny-indywidualne
- **Piłka nożna: UKS RAP Rybnik (Rybnicka Akademia Piłkarska)**. Grafik i opłaty to zwykły tekst na stronie klubu: tabela grup z dniem, godziną i halą. Wpisane ręcznie, ale to dobry kandydat na parser.  Obserwujemy.
  Strona ma błędy w grafiku (data „6.01” przy piątku, dwa numery hali SP5), więc sporną sesję pominąłem. Grafik jest na tydzień 4–8.01.2027.
  https://www.raprybnik.com/harmonogram
  https://www.raprybnik.com/oplaty
- **Piłka nożna: Akademia MTS Rybnik**. Strona klubu podaje grupy, składkę i kontakt, ale nie dni ani godzin (ustala je trener przy zapisie).  Obserwujemy.
  Dni treningów trzeba zapytać u trenera.
  https://mtsrybnik.pl/
- **Pływanie: szkoły na pływalni Yntka (lista MOSiR)**. MOSiR wymienia na stronie pływalni Yntka (ul. Powstańców Śląskich 40/42) firmy uczące pływać: Duda Sport, Szkołę Pływania Misiek i aqua aerobik (Antidotum). Bez dni, godzin i cen.  Obserwujemy.
  Misiek i Duda Sport mają własne wpisy (obie szkoły zapisują przez ActiveNow). Strażnik pilnuje tej strony, żeby wyłapać nowe szkoły na Yntce.
  https://mosir.rybnik.pl/obiekty/plywalnia-yntka-i-sala-gimnastyczna-w-rybniku/opis-obiektu
- **Pływanie: Akademia Dobrej Formy (pływalnia Akwarium)**. Strona podaje wiek (od 5 lat), rodzaj grup i telefon, ale nie podaje cen ani godzin.  Obserwujemy.
  Cennik jest tylko wzmiankowany (zmiana od 1.01.2023), bez kwot.
  https://www.akademia.rybnik.pl/
- **Pływanie: Skoczowski Sport (Elektrownia, Akwarium)**. Firma nie ma systemu zapisów w sieci. Strona (skoczowskisport.pl) publikuje harmonogramy jako obrazki, a zapisy jako ogłoszenia w Aktualnościach, w których tytule jest dzień, godzina i basen. Cen i wieku grup nie podaje poza „dzieci od 4 lat”.  Obserwujemy.
  Wpisałem dwie godziny z listopadowych ogłoszeń: wtorek 19:00 (mały basen) i piątek 16:00 (duży basen), pływalnia Fundacji Elektrowni Rybnik. Firma uczy też na pływalni Akwarium, ale bez godzin w tekście. Linku do ActiveNow na stronie nie znalazłem (sprawdzone na stronie głównej, ofertach i ogłoszeniach).
  https://www.skoczowskisport.pl/aktualnosci/
  https://www.skoczowskisport.pl/oferta/nauka-plywania-dla-dzieci/
- **Pływanie: pozostałe szkoły na pływalni Akwarium (lista MOSiR)**. MOSiR wymienia firmy uczące pływać na tej pływalni, każdą z telefonem, bez wieku, dni i cen. Harmonogram MOSiR na stronie pływalni podaje tylko aqua aerobik i gimnastykę dla seniorów, bez szkół pływania.  Obserwujemy.
  Firmy: Nauczymy pływać, Swimmer, KSR TKKF „Sokół” (stron nie znalazłem, tylko telefony z MOSiR). Skoczowski Sport, Duda Sport, Lionki i Akademia Dobrej Formy mają osobne wpisy.
  https://mosir.rybnik.pl/obiekty/kompleks-akwarium-plywalnia/opis-obiektu
  https://mosir.rybnik.pl/obiekty/kompleks-akwarium-plywalnia/harmonogram-zajec
- **Zespół Edukacyjno-Artystyczny Przygoda (ul. Świerklańska 42a)**. Plan zajęć jest w dwóch plikach PDF z tabelami o pionowych nagłówkach i kodach sal, więc czytnik stron daje pomieszany tekst. Plan plastyczny odczytałam ze zrzutów w przeglądarce w chmurze i wpisałam godziny oraz wiek wszystkich grup. W planie tanecznym grupy mają nazwy bez wieku i bez objaśnień (Kamelki, Wolfart i inne), więc jest tylko wpis zbiorczy.  Obserwujemy.
  Plan na rok szkolny 2026/2027, odczytany 19.12.2026. Przyjęcie wymaga wniosku w sekretariacie. Pliki mają warstwę tekstową, więc parser PDF (pdfplumber) jest realny, ale potrzebuje pliku do prób i uruchomienia w Actions. Strażnik wychwyci nowe pliki planu.
  https://przygoda-rybnik.pl/zajecia/
- **Magma Fitness & Kids (ul. 3 Maja 7)**. Grafik i cennik są publiczne w systemie zapisów FITSSEY (nie trzeba się logować), ale ładują się skryptem. Odczytane przeglądarką (tydzień 21–25.12.2026) i wpisane ręcznie, razem z informacją o karcie Multisport.  Obserwujemy.
  Do automatu: FITSSEY ładuje grafik z własnego API, więc potrzebna jest przeglądarka bez ekranu (Playwright) albo odnalezienie adresu API. Po pierwszym uruchomieniu w Actions sprawdzimy, czy da się go czytać zwykłym zapytaniem. Cennik dziecięcy: 45 zł za wejście, 160 zł za 4, 260 zł za 8.
  https://magmafitness.pl/oferta/zajecia-dla-dzieci
- **Szkoła Tańca Rondo (ul. Wysoka 15)**. Grafik i cennik są tekstem na stronie szkoły. Nie sprawdzałam jeszcze, czy układ strony jest na tyle stały, żeby czytał go program, więc odczytano je 19.12.2026 i wpisano ręcznie: przedszkolaki, mix taneczny 7–12 lat i grupa kontynuacji. Szkoła jest w oficjalnej wyszukiwarce Multisport z kartami Kids.  Obserwujemy.
  Brak w danych: grupy Juniorzy ST i LA (wiek i cena nie są podane) oraz zajęcia dla dorosłych. Do automatu: parser grafiku, jeśli układ okaże się stały. Pierwsze zajęcia dla dzieci są za darmo (informacja ze strony).
  https://szkolatancarondo.pl/grafiki-2/
  https://szkolatancarondo.pl/cennik/

### Da się zautomatyzować, jeszcze nie napisane (3)

- **Katalog klubów sportowych MOSiR**. Podaje obiekt, dni, składkę, stronę i e-mail każdego klubu (judo, szachy, szermierka, pływanie, lekkoatletyka). Dobry kandydat na źródło automatyczne, ale moje narzędzia widzą tylko streszczenie strony.  Obserwujemy.
  Dyscypliny zespołowe (piłka nożna) nie otworzyły się wcale.
  https://mosir.rybnik.pl/aktywny-rybnik/sport-i-rekreacja/dyscypliny-indywidualne
- **Pływanie: pływalnia Fundacji Elektrowni Rybnik (ul. Podmiejska 47)**. Strona fundacji nie otworzyła się moim narzędziom (blokada robots.txt), więc nie widziałem jej grafiku pływalni ani innych szkół, które tam uczą.
  Wiem tylko, że Lionki uczą tam w poniedziałki, środy i czwartki. Resztę trzeba sprawdzić w przeglądarce.
- **Multisport: obiekty z kartami Kids w Rybniku**. Oficjalna wyszukiwarka Multisport ładuje wyniki skryptem, więc listę odczytano przeglądarką (wyszukiwanie „Rybnik”, karty Kids) i wpisano do data/multisport.json. Strona pokazuje ją w zakładce Zajęcia, a znacznik Multisport przy zajęciach mają tylko te, które potwierdza organizator albo wyszukiwarka.
  Do automatu: wyszukiwarka korzysta z własnego API, które da się odnaleźć w ruchu sieciowym przeglądarki. Po jego znalezieniu watcher mógłby co tydzień porównywać listę obiektów w Rybniku. Do tego czasu odśwież listę ręcznie (data i źródło są w pliku).
  https://www.kartamultisport.pl/multisport/wyszukiwarka-obiektow

### Tylko obrazki albo posty społecznościowe (3)

- **Klub Rodzica w Rybniku (Smyko, Sensoplastyka i inne)**. Grafik na Facebooku jest zdjęciem. Strona twojklubrodzica.pl ma sekcję „grafik”, ale moje narzędzia widziały ją pustą.  Obserwujemy.
  Zajęcia są wpisane ręcznie. Grafik na styczeń 2027 (Smyko Multisensoryka, Sensoplastyka w MOK Radlin, Klub Rodzica i Przesypywanki w BazaLab) wpisany 31.12.2026 ze zdjęcia posta. Co miesiąc grafik pojawia się jako obrazek, więc wymaga nowego zdjęcia. Strażnik sprawdzi raz w tygodniu, czy grafik na stronie zmienił się w tekst.
  https://twojklubrodzica.pl/#grafik
- **Masterworks Dance Studio (Rybnik, Żory, Czerwionka-Leszczyny)**. Grafik Rybnika jest obrazkiem na podstronie masterworksds.com/rybnik (godziny rozpoczęcia i grupy wiekowe). Odczytałem go i wpisałem ręcznie. Cen na stronie nie ma, tylko telefon.  Obserwujemy.
  Obserwujemy też, czy ogłosili półkolonie na ferie i wakacje 2027.
  https://www.masterworksds.com/rybnik
- **Judo: Kejza Team**. Harmonogram na stronie klubu jest obrazkiem (tabela dni i godzin) z legendą grup. Odczytałem go z obrazka i wpisałem ręcznie. Składki są tekstem na podstronie „Zapisy i płatność” (150 zł, drugie dziecko 100 zł).  Obserwujemy.
  Strażnik sprawdza stronę, żeby wychwycić nowy obrazek po zmianie grafiku. Automat wymagałby rozpoznawania tekstu z obrazka.
  https://kejzateam.rybnik.pl

### Nie znaleziono publicznego źródła (1)

- **Piłka nożna: inne kluby dla dzieci**. Poza RAP i MTS nie znalazłem publicznej oferty dla dzieci. Akademia przy ROW 1964 daje w wyszukiwarce same mecze, a lista klubów zespołowych MOSiR nie otworzyła się moim narzędziom.
  Podaj nazwę konkretnego klubu lub szkółki, a ją sprawdzę.

### Odłożone (poza zakresem albo mało warte) (1)

- **Pływanie: Fikołek (basen Budowlanka, ul. Świerklańska 42)**. Strona podaje wtorek 19:00 i czwartek 20:00 po 45 zł za 55 minut, ale według wyszukiwarki ma około czterech lat.
  Strona: fikolek.eu (podstrona Pływanie, tylko po http). Nie wpisałem tego do zajęć, bo ceny i godziny mogą być dawno nieaktualne. Warto zadzwonić i sprawdzić, czy zajęcia jeszcze są.

## Półkolonie (7)

### Wpisane ręcznie (strażnik pilnuje zmian) (6)

- **Półkolonie: Dom Kultury Boguszowice**. Dwa turnusy (18–22 i 25–29 stycznia 2027), 7–12 lat, 690 zł. Strefa Zajęć ma jeden wpis z datą pierwszego turnusu, więc terminy dopisałem ręcznie.  Obserwujemy.
  Wakacje 2027: strażnik wypatrzy nowy wpis.
  https://dkboguszowice.pl/wydarzenie/ferie-zimowe-2027-polkolonie-dla-dzieci/
- **Półkolonie: MOK Radlin „Zima w kolorach”**. 18–22 stycznia 2027, 450 zł. Wiek nie jest podany. Dane z ogłoszenia w prasie.  Obserwujemy.
  https://mok.radlin.pl/wydarzenia-harmonogram.html
- **Półkolonie: Bricks 4 Kidz**. Dwa turnusy w styczniu 2027 (5–7 i 7–11 lat), 870 zł. Terminów wakacji 2027 strona jeszcze nie podaje.  Obserwujemy.
  https://bricks4kidz.pl/rybnik/nasze-aktywnosci/polkolonie/
- **Półkolonie: Twój Robot**. Jeden turnus 18–22 stycznia 2027 w trzech grupach wiekowych. Promocja do 22.12.2026.  Obserwujemy.
  https://twojrobot.pl/miasto/rybnik/polkolonie/
- **Półkolonie: MOSiR (Pływalnia Yntka, Bushido na Nowinach)**. Zapisy ruszyły 11.12.2026, ale strona nie podaje jeszcze terminów, wieku ani ceny. Wpisałem sam fakt półkolonii w ferie.  Obserwujemy.
  Strażnik zgłosi, gdy strona dostanie treść.
  https://mosir.rybnik.pl/o-nas/wypoczynek-dzieci-1/polkolonie-2027
- **Przeglądy półkolonii: rybnicka.eu, wolnedni.com, esil.pl**. Serwisy zbiorcze, z których sprawdzałem, czy nie ominęliśmy organizatora. Nie pobieramy z nich danych, bo to przedruki ogłoszeń.  Obserwujemy.
  Ferie zimowe 2027 w woj. śląskim trwają od 18 do 31 stycznia.
  https://wolnedni.com/ferie-zimowe-rybnik.html
  https://www.rybnicka.eu/aktualnosci/miasto/Polkolonie-w-Rybniku-przeglad-propozycji-na-wakacje/idn:3330

### Da się zautomatyzować, jeszcze nie napisane (1)

- **Półkolonie: Masterworks Dance Studio**. W 2025 robili półkolonie tańca i akrobatyki w ferie i wakacje (6–15 lat). Na 2027 nie znalazłem jeszcze ogłoszenia.  Obserwujemy.
  Strażnik sprawdza ich stronę. Jeśli ogłoszą terminy, dopiszemy je.
  https://masterworksds.com/

## Urodzinki (10)

### Wpisane ręcznie (strażnik pilnuje zmian) (4)

- **Bombon (lizaki, urodziny i warsztaty)**. Cennik urodzin przepisany ręcznie do data/birthdays.json (4 pakiety, ceny pn–czw i pt–sob, dopłata za dodatkowe osoby).  Obserwujemy.
  Rybnik, ul. Wysoka 2. Zalecane od 7 lat. Warsztaty otwarte i dla grup (Zmajstruj lizaka) nie mają na stronie cen ani terminów, więc zostały w notatce przy wpisie.
  https://bombon.info/imprezy-okolicznosciowe/
- **Dżungla, sala zabaw (Hermes)**. Cennik urodzin (48 i 59 zł za dziecko, minimum 6 dzieci) przepisany ręcznie do data/birthdays.json.  Obserwujemy.
  Rybnik, ul. Chrobrego 6. Strona nie podaje limitu wieku. Link „Dojazd” na stronie wskazuje Opole, więc adres bierzemy z podstrony kontaktu.
  https://dzungla.com.pl/urodziny-rybnik/
- **Bricks 4 Kidz Rybnik, urodziny z LEGO**. Pakiety EXPERT, MASTER i VIP (750, 850 i 999 zł za grupę) przepisane ręcznie do data/birthdays.json.  Obserwujemy.
  Wiek 5–12 lat. Strona wymienia tort w pakiecie, a w pytaniach i odpowiedziach pisze, że tortu nie ma, więc wpis każe to potwierdzić.
  https://bricks4kidz.pl/rybnik/nasze-aktywnosci/urodziny/
- **Magma Fitness & Kids, urodziny**. Trzy pakiety (Sportowy 700 zł, Sportowo-kreatywny 900 zł, Tematyczny full 1100 zł za grupę do 10 osób, dopłata 50 zł za osobę) i cennik dodatków są na obrazkach, więc przepisane ręcznie do data/birthdays.json.  Obserwujemy.
  Rybnik, ul. 3 Maja 7. Plakat pisze „od 5 roku życia”. Strona nie podaje zaliczki, wieku granicznego ani dni urodzin (klub jest czynny pn–pt). Strażnik pilnuje strony i trzech obrazków, bo to w nich siedzą ceny.
  https://magmafitness.pl/oferta/urodziny-dla-dzieci

### Da się zautomatyzować, jeszcze nie napisane (2)

- **Kreatywne Dzieci, urodzinki**. Oferta urodzinowa jest na osobnej podstronie, której nie udało się odczytać (robots.txt albo błąd serwera). Do wpisania, gdy będzie czytelna.  Obserwujemy.
  Wpis w zakładce jest tropem bez cennika.
  https://kd-kreatywnedzieci.pl/oferta-zajec-stacjonarnych-i-urodzinek/
- **Kolejne miejsca, które mogą robić urodziny**. Nie znalazłem jeszcze informacji, czy oferują urodziny: Twój Robot, MAMINKA, Klub Rodzica, Masterworks, Przygoda, SOWA w Kopalni Ignacy, Muzeum w Rybniku, Exoticarium (Fundacja Elektrowni).
  Największy zysk: Twój Robot i Kopalnia Ignacy, bo mają własne strony. Przy Fikołkach nie ma lokalizacji w Rybniku (najbliższa w Jastrzębiu-Zdroju).

### Nie znaleziono publicznego źródła (3)

- **Pirat Sala Zabaw (dawny Figloraj)**. Nie znalazłem oficjalnej strony ani aktualnego cennika. Opisy pochodzą z artykułów sprzed kilku lat i z katalogów.
  ul. M. Skłodowskiej-Curie 1b. Trzeba zadzwonić i sprawdzić, czy lokal działa.
  https://www.rybnik.com.pl/wiadomosci,najlepsze-miejsce-rozrywki-dla-dzieci-sala-zabaw-pirat-rybnik,wia5-3321-46065.html
- **Baza u Cioci Kloci (kawiarnia z salą zabaw)**. Artykuł z 20 stycznia 2026 mówi o urodzinach z animatorem, ale nie ma cen, wieku ani telefonu.
  Na ul. Hallera 12D jest też BazaLab. Nie potwierdziłem, czy to ten sam lokal.
  https://rybnik.naszemiasto.pl/baza-u-cioci-kloci-to-nowe-miejsce-na-mapie-rybnika-przestrzen-dla-dzieci-i-rodzicow-z-sala-zabaw/ar/c1p2-28652161
- **Planeta Gigantów, CraftZona, Dance4Kids (urodziny)**. Tylko wzmianki w katalogu bday.love i w artykułach, bez cen i bez stron z ofertą.
  Planeta Gigantów ma w dwóch źródłach inny numer domu przy ul. Broniewskiego (44 i 26).
  https://www.bday.love/miejsca/rybnik/urodziny-dla-dzieci
  https://www.rybnik.com.pl/wiadomosci,dance4kids-tu-zaczyna-sie-pasja-do-tanca,wia5-3321-62838.html

### Odłożone (poza zakresem albo mało warte) (1)

- **bday.love (katalog miejsc na urodziny)**. Katalog z nazwami i adresami sal zabaw i atrakcji. Nie ma cen, więc służy tylko do szukania tropów.
  https://www.bday.love/miejsca/rybnik/urodziny-dla-dzieci

## Miejsca na wycieczki (2)

### Wpisane ręcznie (strażnik pilnuje zmian) (1)

- **Miejsca na wycieczki: Śląska Organizacja Turystyczna (slaskie.travel)**. Lista atrakcji jest wybrana ręcznie (data/places.json), a współrzędne, adresy, godziny i wiek bierzemy ze stron obiektów w oficjalnym przewodniku. Wyszukiwarki po kategoriach: parki linowe, kąpieliska, aquaparki.
  Przewodnik „Śląskie z dzieckiem” ma gotowe pomysły na wycieczki, także na niepogodę, według regionów. Ceny celowo nie są przepisywane. Na stronach obiektów bywają nieaktualne godziny, więc w opisie jest zawsze link do strony obiektu.
  https://slaskie.travel/search?stype=poi&phrase=Park+linowy&area=0&city=&category=0&distance=&point=
  https://slaskie.travel/search?stype=tags&phrase=kapieliskaslaskie

### Nie znaleziono publicznego źródła (1)

- **Gotowe mapy atrakcji w Google My Maps**. Szukaliśmy publicznych map z atrakcjami dla dzieci w okolicy Rybnika, które dałoby się wczytać jako gotowe dane.
  Nie znaleźliśmy żadnej aktualnej, sensownej mapy. Są trasy na stronach turystycznych (mapa-turystyczna.pl, Decathlon Outdoor), ale bez listy atrakcji dla dzieci. Dlatego lista jest dobrana ręcznie.
