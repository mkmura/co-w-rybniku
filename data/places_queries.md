# Jak szukamy miejsc do zakładki „Miejsca”

Ten plik jest po to, żeby nie układać listy zapytań od nowa. Przy każdym przejściu dopisujemy, co już sprawdzone, i zostawiamy w „Do sprawdzenia” to, co czeka. Dane trafiają do `data/places.json`.

## Zasady

- Zasięg: do 100 km od Rybnika w linii prostej (walidacja w `scraper/places.py`, `MAX_KM`). Czechy po drugiej stronie granicy (Ostrawa, Beskidy) też się liczą.
- Bierzemy miejsca, w których dziecko coś robi: plac zabaw, park linowy, zwierzęta, woda, pociągi, nauka, szlak z zadaniami albo bajkowymi postaciami.
- Nie dopisujemy głazów, pojedynczych pomników, tablic, kapliczek ani skwerów bez atrakcji, nawet jeśli Mapy Google mają je jako „atrakcję turystyczną”.
- Każde miejsce sprawdzamy na stronie obiektu albo w slaskie.travel, a jeśli jej nie ma, wystarcza wizytówka w Mapach Google, ale tylko gdy spełnia progi z sekcji „Wyszukiwanie w Mapach Google”. Samo hasło z bloga nie wystarcza. Opis z samej wizytówki ograniczamy do tego, co mówią opinie i kategoria, a telefon wpisujemy do opisu, bo strony obiektu brak.
- Współrzędne: pierwszy wybór to „wskazówki dojazdu” w slaskie.travel. Gdy ich nie ma, bierzemy pinezkę z wizytówki w Mapach Google (w linku `!3d…!4d…` albo kod plus) i dopisujemy ją do wyjątków w polu `_comment`. Nie zgadujemy.
- Status w Mapach Google („Zamknięte na stałe”, „Tymczasowo zamknięte”) sprawdzamy przed dodaniem. Zamknięte na stałe nie wchodzi na listę.
- Pole `free`: `true`, gdy źródło mówi, że wstęp jest bezpłatny. `false`, gdy to obiekt z biletami (cennika nie przepisujemy, bo się zmienia). Brak pola oznacza, że ceny nie potwierdzono.

## Hasła ogólne (Mapy Google i wyszukiwarka)

Szukamy z miastem lub punktem środkowym z listy niżej.

- atrakcje dla dzieci
- plac zabaw tematyczny, duży plac zabaw, wodny plac zabaw
- park rozrywki dla dzieci, rodzinny park rozrywki
- park linowy, park linowy dla dzieci, park trampolin
- sala zabaw, kryty plac zabaw (na deszcz)
- mini zoo, zagroda edukacyjna, zagroda alpak, stadnina, kucyki, jazda konna dla dzieci
- skansen, gospodarstwo edukacyjne, ogród doświadczeń, park nauki
- kolejka wąskotorowa, kolejka parkowa, muzeum kolejnictwa
- kąpielisko, basen z zjeżdżalniami, aquapark
- bajkowy szlak, ścieżka edukacyjna dla dzieci, ścieżka z zadaniami, szlak z krasnalami
- Czechy: atrakcje pro děti, pohádková stezka, dětské hřiště, zábavní park, ZOO

## Hasła szczegółowe (konkretne nazwy do sprawdzenia)

Park Tematyczny nad Nacyną, Pluskadełko, Skatepark Rybnik, Park Kozie Górki, Fikolandia i Baza u Cioci Kloci (Wodzisław), Park Trampolin w Jarze Południowym (Jastrzębie-Zdrój), Sensory park Tarnogórska 129 (Gliwice), Park Przygód i Atrakcji Wilkowice, Bajka Pana Kleksa, Alpakarnia Poczesna, Hokus Pokus Żarki, Dream Park Ochaby, Staw Rzęsa Siemianowice, Księża Góra Radzionków, Egzotarium Sosnowiec, GEOsfera Sadowa Góra, Ogrody Kapias Goczałkowice, Park Ogrodzieniec, Szyszka Park Szczyrk, Park w Deche Bielsko-Biała.

## Punkty środkowe wyszukiwania (lat, lon)

| Miejsce | Współrzędne |
|---|---|
| Rybnik | 50.0971, 18.5463 |
| Katowice | 50.2649, 19.0238 |
| Gliwice | 50.2945, 18.6714 |
| Bielsko-Biała | 49.8225, 19.0458 |
| Cieszyn | 49.7497, 18.6328 |
| Racibórz | 50.0919, 18.2194 |
| Ostrawa | 49.8209, 18.2625 |
| Opole (skraj zasięgu) | 50.6751, 17.9213 |

W Mapach Google: `https://www.google.com/maps/search/<hasło>/@<lat>,<lon>,12z?hl=pl`. Wyniki są w liście po lewej, a link każdego wyniku zawiera współrzędne.

## Portale, z których bierzemy kandydatów

- Śląskie z Dzieckiem (Śląska Organizacja Turystyczna): zdzieckiem.slaskie.travel. Listy: parki rozrywki `object_type[]=195`, zoo i ogrody `196`, skateparki `882`, parki linowe `stype=tags&phrase=parklinowypoi`, zagrody edukacyjne `zagrodyedukacyjnedladziecipoi`, trasy edukacyjne `trasyedukacyjnedladzieci`, trasy piesze dla dzieci `trasypieszedladzieci`, wyprawy przyrodnicze `wyprawyprzyrodniczezdziecmipoi`. Wyszukiwanie po frazie: `search?stype=poi&phrase=plac+zabaw`. Strona obiektu ma współrzędne w linku „wskazówki dojazdu”.
- slaskie.travel i beskidy.travel (oficjalny przewodnik, trasy i obiekty).
- familek.pl (listy miejsc per miasto), kompasik.pl (per miasto, z informacją o płatności), rybnikinfo.pl, atrakcjedzieciece.pl, polskieszlaki.pl.
- gospodarstwaedukacyjne.pl (Szlak Gospodarstw Edukacyjnych).
- orlegniazda.pl, slaskiesmaki.pl, zabytkitechniki.pl, przyroda.slaskie.travel (tematyczne szlaki województwa).
- Czechy: kudyznudy.cz (naučné stezky, výlety pro děti), turistika.cz.

## Szlaki jak Utopiec

Bajkowy Szlak Utopca w Brennej jest zwykłym szlakiem pieszym z rzeźbami, tabliczkami i zadaniami dla dzieci. Takie szlaki nie mają wspólnego oznaczenia, bo każda gmina robi swoje. Znajdziemy je tak:

1. Lista „trasy edukacyjne dla dzieci” w zdzieckiem.slaskie.travel (tag `trasyedukacyjnedladzieci`), z mapą trasy i opisem.
2. Hasła „szlak bajkowy”, „ścieżka z zadaniami”, „aleja bajek”, „szlak z rzeźbami” plus nazwa miejscowości.
3. Dla Czech: „pohádková stezka”, „stezka pro děti”, „hra se razítky”.

Do listy bierzemy tylko szlaki zrobione dla dzieci (postacie, zadania, gra terenowa, stemple), nie zwykłe ścieżki przyrodnicze z tablicami.

## Mapy Google: co już przejrzano

| Hasło i obszar | Kiedy |
|---|---|
| sala zabaw dla dzieci, okolice Rybnika | 2027-01-01 |
| atrakcje dla dzieci Ostrava | 2027-01-01 |
| Kolejkowo, Funzeum, House of Air, Gliwice | 2027-01-01 |
| park linowy (Rybnik, Radlin, Żory, Wodzisław, Racibórz) | 2027-01-01 |
| kolejka wąskotorowa, zagroda, mini zoo, stadnina | wcześniej |

## Wyszukiwanie w Mapach Google (obowiązkowy krok, 2027-01-02)

**Dlaczego AnimalWorld w Zabrzu nas ominął.** Do rundy 3 kandydatów brałam głównie z portali (zdzieckiem.slaskie.travel, slaskie.travel), czyli z list, które ktoś ręcznie redaguje. Prywatne mini zoo, zagrody i sale zabaw tam po prostu nie trafiają. Wyszukiwań w Mapach Google było kilka i tylko dla wybranych miast (Rybnik, Radlin, Żory, Wodzisław, Racibórz, Ostrawa), a zoo i zagrody w Zabrzu, Gliwicach i Mikołowie nigdy nie były sprawdzane. Do tego sama ustaliłam regułę „wizytówka Google nie wystarcza”, która wycinała wszystko bez własnej strony. Po jednym zapytaniu „mini zoo zagroda dla dzieci Zabrze” AnimalWorld jest pierwszym wynikiem (4,7 gwiazdki, ponad 1400 opinii).

**Jak szukamy od teraz.** Narzędzie wyszukiwania miejsc (Google) pokazuje nazwę, adres, współrzędne, ocenę, liczbę opinii, godziny i telefon. Siatka: kategoria razy okolica, zawsze z nazwą miasta w zapytaniu.

- Kategorie: mini zoo i zagroda dla dzieci, park trampolin, sala zabaw (kryty plac zabaw), tematyczny plac zabaw, park linowy, park rozrywki, basen z zjeżdżalniami i aquapark, kolejka wąskotorowa i skansen, muzeum lub centrum nauki dla dzieci, stadnina i jazda konna dla dzieci, szlak z zadaniami.
- Okolice (środek zapytania): Rybnik, Żory i Wodzisław, Jastrzębie-Zdrój, Racibórz, Gliwice i Zabrze, Katowice i Tychy, Pszczyna, Bielsko-Biała, Ostrawa.
- Progi: ocena co najmniej 4,0 (do rundy 5 było 4,3; obniżone 2.01.2027 na prośbę użytkowniczki, przy czym i tak czytamy opinie i odrzucamy miejsca z ostrzeżeniami), co najmniej 100 opinii (dla obiektów do 15 km od Rybnika 50), wizytówka ma godziny (czyli działa), dystans do 100 km. Odrzucamy wizytówki z kilkoma opiniami i te z „zamknięte na stałe”. Uważamy na miejscowości o tej samej nazwie w innym województwie (Jastrzębie pod Toruniem).
- Zapis: źródło „Mapy Google (wizytówka)” z adresem `https://www.google.com/maps/place/?q=place_id:<id>`, godziny i telefon z wizytówki, opis tylko z opinii i kategorii. Jeśli w wynikach są tylko opinie typu „Super”, a strony nie ma, wpisu nie dodajemy, tylko zostawiamy w „Do sprawdzenia”.

**Siatka: co już przeszukano.**

| Kategoria | Okolice | Data |
|---|---|---|
| mini zoo i zagroda | Zabrze, Rybnik, Gliwice, Jastrzębie/Żory/Wodzisław | 2027-01-02 |
| park trampolin | Rybnik; Gliwice, Zabrze, Katowice | 2027-01-02 |
| sala zabaw | Gliwice, Zabrze | 2027-01-02 |
| tematyczny plac zabaw | Rybnik, Żory, Wodzisław (nic nowego) | 2027-01-02 |
| mini zoo, zagroda, alpaki | Katowice, Tychy i Mikołów, Bielsko-Biała i Cieszyn, Racibórz, Ostrawa i Karwina, okolice Rybnika | 2027-01-02 |
| sala zabaw | Katowice, Tychy, Pszczyna, Bielsko-Biała, Racibórz, Ostrawa; Knurów, Czerwionka-Leszczyny, Jastrzębie-Zdrój, Mikołów, Żory, Ruda Śląska | 2027-01-02 |
| park trampolin | Jastrzębie-Zdrój i Wodzisław (brak wyników), Ostrawa | 2027-01-02 |
| park linowy | Katowice, Tychy, Pszczyna, Gliwice, Zabrze, Bielsko-Biała, Jastrzębie-Zdrój | 2027-01-02 |
| aquapark i basen ze zjeżdżalniami, kąpielisko | Katowice, Gliwice, Zabrze, Pszczyna, Bielsko-Biała, Racibórz, Wodzisław, Ostrawa, Rybnik, Żory, Jastrzębie-Zdrój | 2027-01-02 |
| skansen, kolejka wąskotorowa | Śląsk (jedno zapytanie ogólne) | 2027-01-02 |
| centrum nauki, muzeum interaktywne dla dzieci | Katowice, Gliwice i Zabrze, Bielsko-Biała, Cieszyn, Pszczyna, Ostrawa | 2027-01-02 |
| stadnina, jazda konna dla dzieci | Rybnik i Żory | 2027-01-02 |
| tematyczny plac zabaw | Gliwice, Zabrze, Katowice, Tychy, Pszczyna, Bielsko-Biała, Cieszyn | 2027-01-02 |

Jeszcze nie ruszone: nic większego. Stadniny, zagrody, czeskie parki, aquaparki i place zabaw poza Ostrawą (runda 8) oraz skanseny i kolejki wąskotorowe (runda 9) są przeszukane. Place zabaw w Rybniku, Żorach, Wodzisławiu, Raciborzu, Jastrzębiu i Radlinie przeszukane w rundzie 7.

**Uwagi z rundy 5.**

- Narzędzie zwraca godziny na najbliższy tydzień, więc na przełomie roku są w nich dni świąteczne (np. 4–6 stycznia). Jeśli wizytówka ma pole `usual_weekday_hours`, zapisujemy te zwykłe godziny, a nie te z bieżącego tygodnia. Godziny letnich obiektów (kąpieliska, parki linowe) są w styczniu niepewne i opisujemy je jako sezonowe.
- (Zmiana z rundy 6.) Limit „najwyżej dwie sale zabaw na miasto” i zasada „bez zwykłych pływalni” z rundy 5 zostały **zniesione**: były moim pomysłem, nie wymaganiem, i działały wbrew celowi zakładki (szybko znaleźć coś dla dzieci, także w deszczu i zimą). Obowiązują tylko progi z góry tej listy, a odległość i rodzaj wybiera filtr na stronie.
- Wpis odrzucamy tylko z powodu progów (ocena, liczba opinii, brak godzin), ostrzeżeń z opinii albo gdy to nie miejsce dla dzieci (np. pokoje gier dla grup, organizatorzy urodzin bez własnej sali).

## Runda 4 (2027-01-02)

Dodane z Map Google: AnimalWorld w Zabrzu (jest też strona obiektu), Gospodarstwo Wiejska Przygoda (Stanica), Zwierzakowo nad Dokawą (Pszczyna), Zamkowa Zagroda mini zoo (Rudno), Pirat Sala Zabaw (Rybnik), Ninja Park Atrakcji i Figlolandia (Żory), EloMelo i Bawialnia Dyś (Zabrze), Bajkowy Labirynt (Forum Gliwice), Happy Jumper (Zabrze), JUMPCITY (Katowice).

Odrzucone albo odłożone z tego przejścia: Zagroda Pod Kopytkiem (Dzimierz, 5,0 i ponad 850 opinii) bo w opiniach samo „Super”, a strony nie znalazłam, do dopisania po opisie; Zagroda i Ogrodnictwo Niezłe Ziółka (Mikołów) i Owczarkowa Zagroda (Wąsosz), bo wizytówki nie mają godzin; Pini Mini Bawialnia (Zabrze, 143 opinie) i AleGra (Gliwice, 4,2) poniżej progów; mini zoo przy kościele w Zabrzu (4 opinie); Zwierzogród Mini Zoo (Jastrzębie 52, woj. kujawsko-pomorskie, ponad 300 km od Rybnika).

## Runda 5 (2027-01-02)

Dodane z Map Google (30 miejsc):

- Woda: H2Ostróg w Raciborzu, Aquapark Olešná we Frydku-Mistku, Aquacentrum Bohumín, kąpielisko Rajska Fala w Żorach-Roju.
- Park linowy: Park Linowy Zdrojowy w Goczałkowicach-Zdroju (zimą tylko w niedziele 14–18).
- Nauka i muzea: ZEBRA w Zabrzu, Mały Świat Techniki U6 w Ostrawie, Beskidzkie Centrum Zabawki Drewnianej w Stryszawie.
- Zwierzęta: Wełniana Stodoła (alpaki, Rybnik), Mini Zoo w Parku Zamkowym w Żywcu (bezpłatne), Zagroda Żubrów w Raciborzu, stadnina Kabayo w Suszcu.
- Sale zabaw i parki: Guliwer (Katowice), 4Kids (Tychy), Patio Park (Pszczyna), Klub Fikołki (Bielsko-Biała), Gapcio (Racibórz), Funpark Giraffe i HopJump (Ostrawa), KIDDY Park (Cieszyn), Igraszka (Czerwionka-Leszczyny), Przystanek Ciuf Ciuf (Knurów), Wesołkowo (Jastrzębie-Zdrój), Strefa Bajtla (Mikołów), Safari (Ruda Śląska), Alele w Wilkowicach (z listy „Do sprawdzenia”).
- Place zabaw: Park Aktywności w Pszczynie, „Szósty zmysł” w Bielsku-Białej, drewniany plac w Parku Kościuszki w Katowicach, plac przy ul. Parkowej w Tychach-Paprocanach.

Odrzucone albo odłożone:

- Poniżej progów: Gryfne Alpaki (Mikołów, 73 opinie, wizyty tylko po rezerwacji), Dančí obora w Karwinie (78 opinii), Leśny Zakątek w Połomii (bez godzin), Fun4kids (Pszczyna, 68 opinii), MIKLAND (Pszczyna, 82 opinie), Xtreme KiDS Knurów (13 opinii), Figloraj (Żory, 65 opinii, a Żory mają już dwie sale), FILU (Jastrzębie, 36 opinii), Zagroda Uśmiechu Ujena (Bielsko, 60 opinii).
- Po przeczytaniu opinii: Muzeum Fauny i Flory w Jaworzu (dwie ostre opinie o warunkach zwierząt), Beebeelandia w Knurowie (opinie o niebezpiecznym miejscu i braku nadzoru), Sala Zabaw Nibylandia (Katowice, opinie o zimnie), Śmieszek w Żorach (glony, płytka woda), MINI ZOO w Koszycach (ponad 100 km), FunHouse Katowice (salon gier i flipperów dla starszych, nie dla dzieci).
- Bez konkretów: Zagroda Pod Kopytkiem (Dzimierz, 5,0 i 855 opinii, ale w opiniach tylko „Super”, a strony nie znalazłam; piątek–niedziela 15–19), Kolejka Górnośląska w Bytomiu (wizytówka ma „całą dobę”, brak rozkładu jazdy), plac zabaw w Zabrzu bez nazwy (pinezka 50.2877, 18.7682, 135 opinii, liny i pająki linowe; do zidentyfikowania).
- Zwykłe pływalnie: w rundzie 5 pominięte z własnego powodu („to pływalnie do pływania”), dopisane w rundzie 6 (patrz niżej).

## Runda 6 (2027-01-02): zdjęcie limitu

Po uwadze użytkowniczki („ale jak to”) sprawdziłam ponownie sale zabaw, parki trampolin i pływalnie bez limitu na miasto. Zapytania: „sala zabaw dla dzieci” dla Rybnika, Katowic, Bielska-Białej, Tychów, Gliwic, Wodzisławia, Żor, Raciborza, Jastrzębia-Zdroju, Pszczyny, Rudy Śląskiej, Chorzowa, Cieszyna, Mikołowa, Zabrza, Radlina i Rydułtów; „park trampolin” dla Katowic, Bielska-Białej i Tychów; „indoor hřiště pro děti Ostrava”; pływalnie: Rybnik (dwa zapytania), Żory, Wodzisław, Racibórz, Jastrzębie-Zdrój, Gliwice, Zabrze, Katowice, Tychy i Pszczyna.

Dopisane (39): 30 sal zabaw i parków trampolin (Katowice: Nibylandia, Kropka, Fajne Miejsce, KOKO; Bielsko-Biała: Papaja Park, Kraina Kropka, Honolulu, Hakuna Matata, GOjump, Jumpownia; Tychy: Hip-Hop, Psotnikowo, Małolatek, Huhu, Jumpownia; Gliwice: Czary Mary; Żory: Figloraj; Jastrzębie: Magiczna Kraina, Klub Fikołki; Ruda Śląska: Golden Kids, Urwis, Akuko; Świętochłowice: Fun&Sport; Chorzów: HOPSA; Cieszyn: Kids Club; Czechowice-Dziedzice: Wyspa Skarbów; Zabrze: Bajkowy Labirynt, Pini Mini; Ostrawa: Jojopark, Children's Paradise) oraz 9 pływalni (Rybnik: MOSiR przy Jastrzębskiej i pływalnia Elektrowni; Wodzisław: Manta; Racibórz: ZSOMS; Gliwice: Delfin i Olimpijczyk; Katowice: Brynów, Burowiec, Zadole).

Odrzucone z tego przejścia: poniżej progów (pływalnia MOSiR przy ul. Powstańców Śląskich w Rybniku 4,2; Neptun i Mewa w Gliwicach 4,2; Aquarius Kopernik w Zabrzu 4,2; pływalnia przy Markowickiej w Raciborzu 4,1; Family Club Racibórz 4,0; Radocha Pszczyna 4,1; Studio Wrażeń Żory bez godzin; Korona Kids i To Ci Heca Chorzów wg wizytówek zamknięte w poniedziałek, 91 i 65 opinii; Xtreme KiDS Gliwice i Ruda Śląska bez godzin lub 14 opinii); pływalnia MOSiR Tychy (wizytówka bez godzin); nie dla dzieci albo nie sala zabaw (Pixel XL Katowice: pokoje gier dla grup; Fabryka Przygody Zabrze: organizator urodzin; Podkręcone Radlin: lokal z godzinami do 1 w nocy; Jasna Gliwice: centrum sportowe). Nie dopisane z wcześniejszych rund, bo wpisane tylko z powodów progów: Gryfne Alpaki, Fun4kids i MIKLAND (Pszczyna) itd., patrz wyżej.

### Runda 7 (2027-01-02): próg 4,0 i reszta obszarów

Zapytania: „plac zabaw” dla Rybnika, Żor, Wodzisławia, Raciborza, Jastrzębia-Zdroju oraz Radlina i Rydułtów; „pływalnia Pszczyna”, „basen kryty Bielsko-Biała”.

Dopisane (10): miejsca z oceną 4,0–4,2 znalezione wcześniej (Neptun w Gliwicach, Aquarius Kopernik w Zabrzu, MOSiR przy Powstańców Śląskich w Rybniku, Jungle i AleGra w Gliwicach) oraz nowe (Skwer POW w Rybniku, Park Sensoryczny w Rydułtowach, pływalnie Troclik i AQUA w Bielsku-Białej, park wodny Tropikana w Wiśle).

Odrzucone albo odłożone: pływalnia Mewa w Gliwicach (4,2, opinie bez treści), Zabrzański Kompleks Rekreacji przy pl. Krakowskim (4,0, opinie o nieuprzejmej obsłudze), MOSiR Czechowice-Dziedzice (4,1, mieszane opinie, głównie stadion), MOSiR Basztowa w Pszczynie (wizytówka z godzinami biurowymi, nie wiadomo, które miejsce to kąpielisko; do sprawdzenia latem), POSiR Pszczyna (hala sportowa), Family Club Racibórz (klub nocny), Park Jordanowski, Park Zamkowy i Park Roth w Raciborzu oraz Ośrodek Wypoczynku Niedzielnego w Jastrzębiu (duże parki, opinie bez treści o dzieciach; do opisania, gdy będzie z czego), Pluskadełko w Rybniku (już w jednym wpisie z Kamieniem), Park Cegielnia w Żorach (już w wpisie o parku linowym), place zabaw z kilkudziesięcioma opiniami lub mniej (Radlin, Wodzisław, Jastrzębie), pływalnia Markowicka w Raciborzu (letnia, 4,1, godziny z wizytówki nie pasują do sezonu).

Nadal nieprzeszukane (po rundzie 7): skanseny i kolejki osobno dla każdej okolicy. Stadniny i Czechy zostały przeszukane w rundzie 8.

### Runda 8 (2027-01-02): stadniny, zagrody i Czechy poza Ostrawą

Zapytania (Mapy Google): stadniny w Raciborzu, Wodzisławiu, Pszczynie, Gliwicach i Jastrzębiu; zagrody zwierząt (Racibórz, Wodzisław, Pszczyna, Gliwice, Bielsko, Cieszyn); kucyki (Katowice, Tychy); agroturystyka na Śląsku. Czechy (po czesku): dětský park i aquapark w Karvinej, Havířovie i Frýdku-Místku, zábavní park i lanový park w Opawie, Ostrawie i Frýdku-Místku, minizoo (Opava, Havířov, Karviná), indoor hřiště (Havířov, Karviná, Český Těšín, Třinec), koupaliště (Karviná, Havířov, Opava).

Dopisane (21): 5 stajni (Standura w Łące, Lukasyna, SandEta, Tynka w Skrzyszowie, Rancho Broszka w Tychach), w Czechach park Boženy Němcové z mini zoo w Karwinie, baseny STaRS i Havířská w Karwinie, Water World Sareza i Bang Bang w Ostrawie, Toboga i Hippo w Opawie, mini zoo w Opawie i we Wędryni, Mini farma Relax w Cierlicku, BoboPark Čeladná, place zabaw w Hawierzowie (Fibichova, Centralny Park, miasteczko ruchu w Šumbarku), Gajánek w Trzyńcu, kąpielisko w Opawie (sezonowe).

Odrzucone albo odłożone: poniżej progów (Maxík Karviná 42 opinie, Zookoutek Fryštát 31 opinii, Park Dakol 22, KennyPark 16, Prckův ráj Havířov 3,8, Dětský svět Breda Opava 3,5, Katowice Riding Club 3,8), bez godzin (Stajnia Capriola 4,0, Respondek Ranch, Stajnia Bogdanka, Lanový park Veverák 100 km), nie dla dzieci albo niejasne (Relax Centrum Třinec to restauracja i wellness, Lesopark Třinec to zwykły las, Dětské hřiště w Karvinie to ten sam park co Boženy Němcové). Pokazowa Zagroda Żubrów w Pszczynie i pozostałe zagrody (Aqua Brax, Zagroda Żubrów w Raciborzu, Zwierzakowo, Wiejska Przygoda, Mini Zoo Żywiec) już były na liście. Wpisy bez godzin w wizytówce (Standura, gdzie Mapy pokazują tylko „całą dobę”, oraz kąpielisko w Opawie) nie mają pola `hours`.

Nadal nieprzeszukane: brak większych białych plam. Do sprawdzenia zostają pojedyncze miejsca z listy „Do sprawdzenia” (np. Skatepark Rybnik, Park Kozie Górki, Fikolandia, Chatka Puchatka, Kopalnia Guido).

### Runda 9 (2027-01-02): skanseny i kolejki wąskotorowe

Zapytania (Mapy Google, okolica 100 km od Rybnika): skansen / muzeum pod gołym niebem na Śląsku, w Małopolsce (Wadowice, Wygiełzów, Zator), w Cieszynie, Wiśle i Ustroniu; kolejka wąskotorowa na Śląsku i w Małopolsce (Żywiec, Bielsko), Bytom, Tarnowskie Góry, Gliwice; skansen kolejowy i muzeum kolejnictwa; po czesku: skanzen (Ostrawa, Frýdek-Místek, Nový Jičín, Opava, Hlučín, Krnov, Bruntál), Valašské muzeum v přírodě, úzkorozchodná železnice, muzeum Tatra w Kopřivnicy, obora Hukvaldy.

Dopisane (9): skanseny w Wygiełzowie i Sidzinie, parowozownia kolei wąskotorowej w Bytomiu-Karbiu (jeden wpis na całą linię Bytom–Miasteczko Śląskie–Tarnowskie Góry), skansen w Rožnovie pod Radhoštěm, kolejka w Osoblazie, Muzeum Kolejnictwa w Ostrawie, Muzeum Regionalne Na Grapie w Jaworzynce oraz dwa muzea Tatry w Kopřivnicy (osobowe i ciężarowe, bilet łączony).

Odrzucone albo odłożone: skansen Chabówka (4,6, ale ok. 114 km), Skansen Kowalski w Woźnikach (14 opinii), skanzeny w Malých Hošticach (5 opinii) i w Bolaticach (26 opinii), Krňovice i Zahradní železnice (ponad 100 km), Obora Hukvaldy (4,8, ale opinie bez treści, a godziny wyglądają na letnie), zwykłe muzea regionalne bez wątku dla dzieci (Muzeum Beskidzkie w Wiśle, Muzeum Śląska Cieszyńskiego, Muzeum Novojičínska, Dworzec Dobrych Myśli w Ustroniu to kawiarnia), pozostałe przystanki kolejki w Bytomiu, Miasteczku Śląskim i Tarnowskich Górach (ta sama linia co wpis z Karbia), Średniowieczna Wioska w Chorzowie (część Górnośląskiego Parku Etnograficznego, który już jest na liście), stacja Paproć w Rudach (ta sama kolej co wpis „Kolej Wąskotorowa w Rudach”).

## Sprawdzone i odrzucone

- Stacyjkowo (Rudy): zamknięte na stałe, wpis usunięty.
- Grzybówka w Rybniku: to tylko projekt z budżetu obywatelskiego, odrzucony do głosowania na 2027, nie ma go w terenie.
- Pluskadełko (ul. Hotelowa 12): jest 260 m od kompleksu w Kamieniu, więc opisane w jednym wpisie „kamien”.
- Park Linowy Zdrojowy w Goczałkowicach-Zdroju: był odrzucony z powodu braku oficjalnej informacji poza wizytówką Google, dodany w rundzie 5 (ocena 4,6 i ponad 100 opinii).
- Pirat Sala Zabaw Rybnik i Funpark Giraffe Ostrawa były tu odrzucone, bo miały tylko wizytówki w Mapach Google. Po zmianie procedury (2.01.2027) są w zakładce; Xtreme KiDS Knurów i Beebeelandia zostają poza nią z powodów z rundy 5.
- Szlak Bajkowe Bielsko-Biała (1,7 km, pięć rzeźb bohaterów bajek, start przy Ratuszu): to spacer po pomnikach w mieście, bez zabawy po drodze. Dodany i zaraz usunięty.
- Zagroda Alpaquero (Międzyrzecze Górne), U Gazdy (Brenna), Zielone Niwy (Niwy): portal opisuje programy dla grup, ale nie podaje zasad wejścia dla rodzin ani godzin. Wrócić, gdy będzie strona z terminami.
- Naukotechnika w Świnnej: godziny 9–17 tylko po wcześniejszym uzgodnieniu, więc nie jest miejscem „na wskoczenie”.
- Park trampolin w Jastrzębiu-Zdroju: żadne źródło poza starą wzmianką go nie potwierdza, wrócić po wpisie z Mapy Google.
- Salamandra w Szczyrku (kolejka górska): strona resortu podaje ją tylko jako pozycję w menu, więc opisana jest w jednym zdaniu przy gondoli.
- Głazy, pomniki i pojedyncze rzeźby bez zabawy: zgodnie z zasadą wyżej nie dodajemy.

## Runda 2 (2027-01-01)

Dodane z Śląskie z Dzieckiem (współrzędne z „wskazówek dojazdu”): Park Miejski w Siewierzu, Park w Deche, Park Miniatur w Żywcu, Dream Park w Ochabach, Bajka Pana Kleksa, Park Ogrodzieniec, Zagroda Folwarczek w Ustroniu, Bajtel Gruba w Zabrzu.

## Do sprawdzenia

- Rybnik i okolice: Skatepark Rybnik (strefa kids, pumptrack), Park Kozie Górki (ścieżka edukacyjna, plac zabaw), Fikolandia i Baza u Cioci Kloci w Wodzisławiu.
- Gliwice i Zabrze: Sensory park przy ul. Tarnogórskiej 129 (bezpłatny, według miasta), Palmiarnia, Zamek Piastowski, Chatka Puchatka w Chudowie, Kopalnia Guido.
- Zagłębie i okolice: Alpakarnia Poczesna, Hokus Pokus Żarki, Staw Rzęsa Siemianowice, Księża Góra Radzionków, Egzotarium Sosnowiec, GEOsfera Sadowa Góra, Ogrody Kapias w Goczałkowicach-Zdroju (zwiedzanie bezpłatne według rybnikinfo.pl).
- Wodne place zabaw: Będzin-Warpie i Katowice-Piotrowice (zdzieckiem.slaskie.travel).
- Zagrody i gospodarstwa: Stefanówka w Nowej Szarlejce, Owczarkowa Zagroda, Agroskałka w Przybynowie, Maciejówka w Ostrowie, Ferma Strusi w Kiełkowicach, Skansen Ochaby, Niezapominajka w Garnku, Centrum Pasterskie w Koniakowie, Mini Zoo Żużela (Opolskie). Strony obiektów na zdzieckiem.slaskie.travel są pod adresami `touristoffer/<id>/…`.
- Szlaki dla dzieci: Beskidzka Ścieżka Planetarna, ścieżki w Ustroniu (Czantoria, Skalica, Olza), ścieżka Malinka w Wiśle, Aleja Bajek w Ustroniu, Brenna (Bukowa–Karkoszczonka), Góra Bucze.
- Czechy: Papilonia, Miniuni w Ostrawie (dane z Sygic mogą być stare, niepotwierdzone), „Po medvědích tlapkách” w Ostravicy i Čeladnej (szlaki z grą ze stemplami), Pohádková stezka Podhoří we Frenštáte pod Radhoštěm, naučná stezka Beskydské nebe.

## Runda 3 (2027-01-01)

Dodane: Szyszka Park i Szczyrk Mountain Resort (slaskie.travel, współrzędne z „wskazówek dojazdu”), Świat Techniki w Ostrawie (Sygic Travel, współrzędne ze stopni przeliczone na ułamki), Skalka Family Park, DinoPark Ostrava, Muzeum Zabawek w Ostrawie, Laguna i Kąpielisko Zdrój w Jastrzębiu-Zdroju (pinezka z Map Google, kod plus przeliczony lokalnie względem Rybnika). Czeskie obiekty: godziny często sezonowe, więc w danych jest opis sezonu, a godziny zostają na stronie obiektu.

## Kontrola linków (2027-01-01)

- `stajnia.eu`: domena wystawiona na sprzedaż, link usunięty (Stajnia na Górce ma kartę na slaskie.travel).
- `sztolniapstraga.pl`: strona przejęta, link zastąpiony przez `kopalniasrebra.pl` (tam bilety do obu obiektów).
- Zmienione adresy: Świat Techniki (dolnivitkovice.cz), Hobbypark (bospor.info), skansen w Pszczynie (https), zagroda żubrów (bez `www`, tylko http).
- Większość adresów podniesiona z http do https (strona wczytała się po https).
- Nie udało się wczytać z naszej strony (timeout, ale to samo dotyczy pewnej strony muzeum w Chorzowie, więc to sieć, nie martwe strony): kapieliskolesne.pl, muzeumgpe-chorzow.pl, parklinowysilesia.eu, opprydultowy.eu. Zostawione bez zmian, do sprawdzenia przez kogoś z Polski.
- Przyciski mają podpis zależny od adresu: „Strona internetowa”, „Strona na Facebooku” albo `url_label` z danych (artykuł, opis szlaku).
- Kąpielisko Leśne (Gliwice): `kapieliskolesne.pl` nie otwierało się z naszej sieci, a zarządca (MZUK Gliwice) ogłosił 29.12.2026 gruntowną modernizację (ekspertyzy: niecki niebezpieczne; projekt do połowy lutego 2027, roboty możliwe od przełomu 2027/2028, brak informacji o sezonie 2027). Przycisk prowadzi do komunikatu zarządcy, w opisie jest uwaga. Do sprawdzenia wiosną, czy basen w ogóle ruszy.


## Identyfikatory miejsc Google (2027-01-02)

Przycisk „Otwórz w Google Maps” prowadził do samych współrzędnych (goła pinezka), a użytkowniczka chce wizytówki miejsca (nazwa, zdjęcia, godziny, opinie). Każdy wpis ma teraz pole `place_id`: dla wpisów z Map Google to identyfikator z linku źródłowego, dla starszych wpisów (ze slaskie.travel i innych źródeł) dopisany z wyszukiwania „nazwa, miejscowość” w Mapach Google. Przyjęty wynik musi leżeć blisko naszej pinezki i mieć tę samą nazwę. Wpisy bez identyfikatora (brak osobnej wizytówki): park linowy dla najmłodszych przy tężni w Paruszowcu i wodny plac zabaw w Tychach (Mapy mają tam tylko zwykły plac zabaw przy ul. Parkowej). Dla takich wpisów przycisk używa współrzędnych.

Przy okazji: pinezka Kąpieliska Leśnego w Gliwicach (slaskie.travel) leżała 2,2 km od adresu Toszecka 137, poprawiona według Map. Mapy Google mają opinie, że Śląski Park Linowy w Chorzowie jest zamknięty lub nie istnieje, a Park Miniatur w Żywcu jest zaniedbany i zamknięty. Nie znaleziono potwierdzenia u organizatorów, więc wpisy zostają z ostrzeżeniem w opisie (do sprawdzenia).

### Poprawka: mini zoo w Karwinie (2027-01-02)
Wpis Karwiny miał identyfikator wizytówki samego parku Boženy Němcové (2432 opinii), a użytkowniczka podała wizytówkę Mini Zoo przy zamku Fryštát („Zookoutek u zámku Fryštát”, 31 opinii). Wpis przełączony na tę wizytówkę i nazwany po zoo. Wniosek: gdy wpis łączy kilka atrakcji w jednym miejscu, a Google ma dla nich osobne wizytówki, bierzemy tę, którą ludzie faktycznie wyszukują (nazwa wpisu = nazwa wizytówki). Próg opinii nie dotyczy takich wpisów, jeśli park jest już na liście.

Strona ładuje teraz skrypty i style z numerem wersji (`?v=` z hasha commita, dopisywane w workflow), żeby telefon nie trzymał starego kodu po wdrożeniu.

### Zdjęte z listy (2027-01-02, za zgodą użytkowniczki)
Śląski Park Linowy w Chorzowie (dwa wpisy: `silesia_linowy` i `mini_linowy_chorzow`, prawdopodobnie ten sam obiekt) i Park Miniatur w Żywcu (`park_miniatur_zywiec`). Opinie w Mapach Google piszą, że są zamknięte lub zaniedbane, a u organizatorów nie udało się tego potwierdzić (strona parklinowysilesia.eu była nieosiągalna). Wrócą na listę, gdy ktoś potwierdzi, że działają (np. wpis z godzinami otwarcia z wizytówki albo strony obiektu). Lista ma teraz 198 miejsc.

### Poprawka linku: Sztolnia Królowa Luiza i Bajtel Gruba (2027-01-02)
Stary adres sztolnialuiza.pl nie odpowiada (błąd połączenia), a wyszukiwarka pokazuje z niego tylko stare kopie stron. Aktualna strona Muzeum Górnictwa Węglowego, które prowadzi Sztolnię, Kopalnię Guido i Park 12C, to kopalniaguido.pl. Wpisy `luiza` (strona „Przed przyjazdem”: adresy i godziny 9–18 codziennie) i `bajtel_gruba_zabrze` (lista obiektów z Parkiem 12C) wskazują tam. Strony muzeum odrzucają automatyczną przeglądarkę (Cloudflare 403), więc adresów nie udało się otworzyć w naszym środowisku, tylko potwierdzić w wynikach wyszukiwania (treść z 2026). Do sprawdzenia przez człowieka.
