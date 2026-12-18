from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

# 25 real, chef-tested high-protein & everyday recipes (Andy Cooks style & modern home cooking).
# Ingredient names must match product names in SEED_PRODUCTS (resolved by exact or prefix match).
SEED_RECIPES: list[dict] = [
    {
        "name": "Chrupiący kurczak teriyaki z ryżem jaśminowym i brokułami (styl Andy Cooks)",
        "base_servings": 1.0,
        "ingredients": [
            ("Pierś z kurczaka (surowa)", 200),
            ("Ryż jaśminowy (suchy)", 80),
            ("Brokuły (świeże/mrożone)", 150),
            ("Sos sojowy", 20),
            ("Miód pszczeli", 12),
            ("Oliwa z oliwek extra virgin", 10),
            ("Czosnek", 5),
        ],
        "notes": (
            "1. Ugotuj ryż jaśminowy; przez ostatnie 4 min wrzuć różyczki brokuła na parę lub do wrzątku.\n"
            "2. Kurczaka pokrój w równe kawałki, oprósz solą i pieprzem, obsmaż na mocno rozgrzanej oliwie po 3 min z każdej strony do złotej skórki.\n"
            "3. Zmniejsz ogień, dodaj posiekany czosnek, sos sojowy, miód i 2 łyżki wody — glazurować 2 min aż sos zgęstnieje i oblepi mięso.\n"
            "4. Podawaj na ryżu z brokułami i opcjonalnym szczypiorkiem."
        ),
    },
    {
        "name": "Wołowina stir-fry z brokułami, czosnkiem i ryżem basmati (styl Andy Cooks)",
        "base_servings": 1.0,
        "ingredients": [
            ("Wołowina rostbef", 180),
            ("Ryż biały basmati (suchy)", 80),
            ("Brokuły (świeże/mrożone)", 150),
            ("Papryka czerwona", 100),
            ("Sos sojowy", 20),
            ("Olej rzepakowy", 10),
            ("Czosnek", 5),
            ("Miód pszczeli", 6),
        ],
        "notes": (
            "1. Pokrój wołowinę w cienkie paski w poprzek włókien, wymieszaj z połową sosu sojowego.\n"
            "2. Ugotuj ryż basmati na sypko.\n"
            "3. Na bardzo rozgrzanym woku/patelni z olejem przesmaż wołowinę szybko przez 2 min i przełóż na talerz.\n"
            "4. Na tę samą patelnię wrzuć brokuły i paprykę na 3–4 min (z 2 łyżkami wody), dodaj czosnek, resztę sosu sojowego, miód i wołowinę — wymieszaj 1 min na dużym ogniu."
        ),
    },
    {
        "name": "Smażony ryż po azjatycku (Egg Fried Rice) z kurczakiem i groszkiem",
        "base_servings": 1.0,
        "ingredients": [
            ("Pierś z kurczaka (surowa)", 160),
            ("Ryż jaśminowy (suchy)", 80),
            ("Jajko kurze (M/L)", 110),
            ("Groszek konserwowy (odsączony)", 80),
            ("Marchew", 60),
            ("Sos sojowy", 20),
            ("Olej rzepakowy", 10),
            ("Szczypiorek", 10),
        ],
        "notes": (
            "1. Ugotuj ryż (najlepiej schłodzony z dnia wcześniej) i pokrój marchew w drobną kostkę.\n"
            "2. Na rozgrzanym oleju usmaż kostki kurczaka z marchewką (ok. 5 min), przesuń na bok patelni.\n"
            "3. Wbij 2 jajka, szybko zetnij jak jajecznicę, po czym dorzuć ryż i groszek.\n"
            "4. Smaż 2–3 min na dużym ogniu, polej sosem sojowym po brzegu patelni dla aromatu i posyp szczypiorkiem."
        ),
    },
    {
        "name": "Kurczak po toskańsku z suszonymi pomidorami, szpinakiem i makaronem",
        "base_servings": 1.0,
        "ingredients": [
            ("Pierś z kurczaka (surowa)", 180),
            ("Makaron pszenny durum (suchy)", 85),
            ("Szpinak świeży (baby)", 60),
            ("Suszone pomidory w oleju (odsączone)", 30),
            ("Śmietana 12%", 50),
            ("Parmezan / Grana Padano", 15),
            ("Oliwa z oliwek extra virgin", 8),
            ("Czosnek", 5),
        ],
        "notes": (
            "1. Ugotuj makaron al dente, zachowując pół szklanki wody z gotowania.\n"
            "2. Obsmaż przyprawioną pierś z kurczaka (sól, pieprz, oregano) na oliwie, pokrój w plastry.\n"
            "3. Na patelni podsmaż czosnek i pokrojone suszone pomidory, dodaj szpinak, śmietanę 12% i 3 łyżki wody z makaronu.\n"
            "4. Wymieszaj sos z makaronem, parmezanem i kurczakiem — gotowe w 15 minut."
        ),
    },
    {
        "name": "Makaron z kurczakiem, zielonym pesto i pomidorkami koktajlowymi",
        "base_servings": 1.0,
        "ingredients": [
            ("Pierś z kurczaka (surowa)", 180),
            ("Makaron pełnoziarnisty (suchy)", 85),
            ("Pesto bazyliowe zielone", 25),
            ("Pomidorki koktajlowe", 120),
            ("Mozzarella kulka (light)", 60),
            ("Oliwa z oliwek extra virgin", 5),
        ],
        "notes": (
            "1. Ugotuj makaron al dente i odlej trochę wody z gotowania.\n"
            "2. Pokrój kurczaka w kostkę, usmaż na odrobinie oliwy z solą, pieprzem i czosnkiem granulowanym.\n"
            "3. Pod koniec dorzuć przekrojone na pół pomidorki koktajlowe na 2 min.\n"
            "4. Zdejmij z ognia, wymieszaj z makaronem, pesto, odrobiną wody z makaronu i porwaną mozzarellą light."
        ),
    },
    {
        "name": "Bolognese wysokobiałkowe z chudego indyka i makaronu pełnoziarnistego",
        "base_servings": 1.0,
        "ingredients": [
            ("Mięso mielone z indyka (chude)", 180),
            ("Makaron pełnoziarnisty (suchy)", 85),
            ("Passata pomidorowa / pomidory krojone", 200),
            ("Cebula biała / żółta", 60),
            ("Marchew", 60),
            ("Czosnek", 5),
            ("Oliwa z oliwek extra virgin", 8),
            ("Parmezan / Grana Padano", 15),
        ],
        "notes": (
            "1. Posiekaj cebulę i czosnek, zetrzyj marchew na drobnej tarce. Zeszklij na oliwie (4 min).\n"
            "2. Dodaj mięso z indyka, rozdrobnij łopatką i smaż aż odparuje woda i lekko się zrumieni.\n"
            "3. Wlej passatę, dopraw bazylią, oregano, solą i pieprzem, duś 12 min.\n"
            "4. Wymieszaj z ugotowanym makaronem i posyp parmezanem."
        ),
    },
    {
        "name": "Łosoś pieczony w miodzie i cytrynie z ryżem basmati i cukinią",
        "base_servings": 1.0,
        "ingredients": [
            ("Łosoś świeży (filet)", 160),
            ("Ryż biały basmati (suchy)", 80),
            ("Cukinia", 180),
            ("Miód pszczeli", 10),
            ("Cytryna (sok)", 15),
            ("Sos sojowy", 10),
            ("Oliwa z oliwek extra virgin", 5),
        ],
        "notes": (
            "1. Rozgrzej piekarnik do 200°C (lub airfryer 190°C). Ugotuj ryż basmati.\n"
            "2. Wymieszaj miód, sok z cytryny i sos sojowy; posmaruj łososia.\n"
            "3. Cukinię pokrój w półplasterki, skrop oliwą i oprósz solą z ziołami.\n"
            "4. Piecz łososia i cukinię obok siebie przez 14–16 min (airfryer: 11–12 min)."
        ),
    },
    {
        "name": "Dorsz pieczony po śródziemnomorsku z ziemniakami i fasolką szparagową",
        "base_servings": 1.0,
        "ingredients": [
            ("Dorsz filet (świeży/mrożony)", 200),
            ("Ziemniaki (surowe)", 300),
            ("Fasolka szparagowa (mrożona/świeża)", 150),
            ("Pomidorki koktajlowe", 100),
            ("Oliwa z oliwek extra virgin", 12),
            ("Cytryna (sok)", 15),
            ("Czosnek", 5),
        ],
        "notes": (
            "1. Ziemniaki pokrój w ćwiartki, wymieszaj z połową oliwy, solą i rozmarynem; piecz 25 min w 200°C.\n"
            "2. Dorsza skrop sokiem z cytryny, natrzyj czosnkiem i resztą oliwy, ułóż z pomidorkami w naczyniu i piecz ostatnie 14 min.\n"
            "3. Fasolkę ugotuj na parze lub w osolonym wrzątku przez 6 min i podaj razem."
        ),
    },
    {
        "name": "Chili con carne z chudej wołowiny, fasoli i ryżu",
        "base_servings": 1.0,
        "ingredients": [
            ("Mięso mielone wołowe (chude 5%)", 180),
            ("Fasola czerwona z puszki (odsączona)", 100),
            ("Kukurydza konserwowa (odsączona)", 60),
            ("Passata pomidorowa / pomidory krojone", 180),
            ("Ryż biały basmati (suchy)", 70),
            ("Cebula biała / żółta", 60),
            ("Oliwa z oliwek extra virgin", 8),
            ("Czosnek", 5),
        ],
        "notes": (
            "1. Podsmaż posiekaną cebulę i czosnek na oliwie, dodaj wołowinę i smaż do zrumienienia.\n"
            "2. Dopraw kminem rzymskim, wędzoną papryką, szczyptą chili i solą.\n"
            "3. Dodaj passatę, odsączoną fasolę i kukurydzę — duś pod przykryciem 15 min.\n"
            "4. Podawaj z ugotowanym ryżem (świetnie smakuje odgrzewane następnego dnia!)."
        ),
    },
    {
        "name": "Krewetki aglio e olio z makaronem durum i szpinakiem",
        "base_servings": 1.0,
        "ingredients": [
            ("Krewetki gotowane / obrane", 180),
            ("Makaron pszenny durum (suchy)", 90),
            ("Oliwa z oliwek extra virgin", 15),
            ("Czosnek", 10),
            ("Szpinak świeży (baby)", 60),
            ("Cytryna (sok)", 15),
            ("Parmezan / Grana Padano", 10),
        ],
        "notes": (
            "1. Ugotuj makaron al dente, zostawiając 1/3 szklanki wody z gotowania.\n"
            "2. Na małym ogniu podgrzej oliwę z cienkimi plasterkami czosnku i płatkami chili przez 2 min (nie spal czosnku!).\n"
            "3. Zwiększ ogień, wrzuć krewetki na 2 min, następnie szpinak, sok z cytryny, makaron i wodę z makaronu.\n"
            "4. Energicznie wymieszaj, żeby powstała emulsja, i oprósz parmezanem."
        ),
    },
    {
        "name": "Poke Bowl z tuńczykiem, ryżem, awokado i ogórkiem",
        "base_servings": 1.0,
        "ingredients": [
            ("Tuńczyk w sosie własnym (odsączony)", 140),
            ("Ryż jaśminowy (suchy)", 80),
            ("Awokado", 70),
            ("Ogórek świeży", 100),
            ("Marchew", 60),
            ("Sos sojowy", 15),
            ("Majonez lekki", 15),
        ],
        "notes": (
            "1. Ugotuj ryż jaśminowy i lekko przestudź (możesz skropić odrobiną octu ryżowego).\n"
            "2. Wymieszaj odsączonego tuńczyka z lekkim majonezem i sosem sojowym (opcjonalnie sriracha).\n"
            "3. Pokrój awokado w plastry, ogórka w kostkę, a marchew zetrzyj w słupki.\n"
            "4. Ułóż wszystko w misce na ryżu — gotowe w 10 min bez smażenia."
        ),
    },
    {
        "name": "Gnocchi z kurczakiem w sosie pomidorowym i roztopioną mozzarellą",
        "base_servings": 1.0,
        "ingredients": [
            ("Pierś z kurczaka (surowa)", 170),
            ("Kopytka / Gnocchi ziemniaczane", 200),
            ("Passata pomidorowa / pomidory krojone", 180),
            ("Mozzarella kulka (light)", 70),
            ("Szpinak świeży (baby)", 50),
            ("Oliwa z oliwek extra virgin", 8),
            ("Czosnek", 5),
        ],
        "notes": (
            "1. Kurczaka pokrój w kostkę, przypraw ziołami prowansalskimi i obsmaż na oliwie (5 min).\n"
            "2. Dodaj czosnek, wlej passatę i wrzuć surowe gnocchi bezpośrednio do sosu (+ 3 łyżki wody).\n"
            "3. Gotuj pod przykryciem 5 min, dorzuć szpinak, a na wierzch połóż plastry mozzarelli light.\n"
            "4. Przykryj na 2 min aż ser się roztopi — jedno naczynie, zero zmywania."
        ),
    },
    {
        "name": "Jednogarnkowa kasza gryczana z indykiem i pieczarkami",
        "base_servings": 1.0,
        "ingredients": [
            ("Pierś z indyka (surowa)", 180),
            ("Kasza gryczana (sucha)", 80),
            ("Pieczarki", 150),
            ("Cebula biała / żółta", 70),
            ("Oliwa z oliwek extra virgin", 10),
            ("Jogurt grecki (2% / light)", 40),
            ("Ogórek kiszony", 100),
        ],
        "notes": (
            "1. Ugotuj kaszę gryczaną na sypko (w stosunku 1:2 z osoloną wodą).\n"
            "2. Na oliwie podsmaż cebulę i pokrojone pieczarki aż odparują i się zrumienią.\n"
            "3. Dodaj pokrojonego indyka, przypraw tymiankiem, słodką papryką, solą i pieprzem; smaż 6 min.\n"
            "4. Wymieszaj na patelni z kaszą i łyżką jogurtu greckiego (poza ogniem), podaj z ogórkiem kiszonym."
        ),
    },
    {
        "name": "Chrupiące tofu w glazurze sojowo-miodowej z ryżem i warzywami",
        "base_servings": 1.0,
        "ingredients": [
            ("Tofu wędzone", 180),
            ("Ryż jaśminowy (suchy)", 80),
            ("Warzywa na patelnię (mrożonka)", 200),
            ("Sos sojowy", 20),
            ("Miód pszczeli", 10),
            ("Olej rzepakowy", 10),
        ],
        "notes": (
            "1. Pokrój tofu w kostkę (osusz ręcznikiem papierowym) i smaż na oleju 5–6 min aż będzie chrupiące z zewnątrz.\n"
            "2. Dorzuć mrożone warzywa na patelnię i smaż 5 min na średnio-dużym ogniu.\n"
            "3. Wlej sos sojowy wymieszany z miodem, karmelizuj 1–2 min i podawaj na ugotowanym ryżu."
        ),
    },
    {
        "name": "Pieczone bataty z wołowiną, awokado i papryką (Tex-Mex Bowl)",
        "base_servings": 1.0,
        "ingredients": [
            ("Mięso mielone wołowe (chude 5%)", 170),
            ("Bataty / słodkie ziemniaki", 280),
            ("Awokado", 70),
            ("Papryka czerwona", 100),
            ("Oliwa z oliwek extra virgin", 8),
            ("Jogurt grecki (2% / light)", 50),
        ],
        "notes": (
            "1. Bataty pokrój w kostkę 2 cm, wymieszaj z oliwą, solą i wędzoną papryką; piecz 22 min w 200°C (airfryer: 15 min).\n"
            "2. Na patelni usmaż chudą wołowinę z kminem rzymskim, czosnkiem i pokrojoną papryką (7 min).\n"
            "3. Złóż miskę: bataty, wołowina, pokrojone awokado i kleks jogurtu greckiego z limonką/cytryną."
        ),
    },
    {
        "name": "Wrap z tortilli pełnoziarnistej z kurczakiem, hummusem i warzywami",
        "base_servings": 1.0,
        "ingredients": [
            ("Tortilla pełnoziarnista (placek)", 124),
            ("Pierś z kurczaka (surowa)", 160),
            ("Hummus klasyczny", 40),
            ("Sałata lodowa / mix sałat", 50),
            ("Pomidor", 100),
            ("Ogórek świeży", 80),
            ("Oliwa z oliwek extra virgin", 5),
        ],
        "notes": (
            "1. Kurczaka pokrój w paski, przypraw przyprawą gyros/papryką i usmaż na odrobinie oliwy (6 min).\n"
            "2. Rozsmaruj hummus na dwóch tortillach, ułóż sałatę, pokrojonego pomidora, ogórka i ciepłego kurczaka.\n"
            "3. Zwiń ciasno w wrapy i opcjonalnie przypiecz po 1 min na suchej patelni dla chrupkości."
        ),
    },
    {
        "name": "Chrupiąca quesadilla z kurczakiem, mozzarellą light i papryką",
        "base_servings": 1.0,
        "ingredients": [
            ("Tortilla pszenna (placek)", 124),
            ("Pierś z kurczaka (surowa)", 150),
            ("Mozzarella kulka (light)", 80),
            ("Papryka czerwona", 80),
            ("Kukurydza konserwowa (odsączona)", 50),
            ("Jogurt grecki (2% / light)", 50),
        ],
        "notes": (
            "1. Usmaż pokrojonego kurczaka z papryką i kukurydzą na suchej lub lekko natłuszczonej patelni (dopraw kminem i papryką).\n"
            "2. Na połówce każdej tortilli rozłóż farsz i pokrojoną mozzarellę light, złóż na pół.\n"
            "3. Podpiecz na suchej patelni po 2 min z każdej strony aż ser się roztopi, podawaj z jogurtem greckim."
        ),
    },
    {
        "name": "Sałatka grecka z grillowanym kurczakiem, fetą i chlebem graham",
        "base_servings": 1.0,
        "ingredients": [
            ("Pierś z kurczaka (surowa)", 180),
            ("Ser feta / sałatkowy", 50),
            ("Pomidor", 150),
            ("Ogórek świeży", 120),
            ("Cebula czerwona", 40),
            ("Oliwki zielone / czarne", 30),
            ("Oliwa z oliwek extra virgin", 10),
            ("Chleb graham / pełnoziarnisty", 70),
        ],
        "notes": (
            "1. Kurczaka natrzyj oregano, solą i pieprzem, usmaż lub zgrilluj i pokrój w plastry.\n"
            "2. Pokrój pomidora, ogórka i czerwoną cebulę w grube kawałki, dodaj oliwki i kostki fety.\n"
            "3. Skrop oliwą z odrobiną soku z cytryny i oregano; podawaj z chrupiącymi grzankami z chleba graham."
        ),
    },
    {
        "name": "Shakshuka z 3 jajkami, fetą i chlebem żytnim na zakwasie",
        "base_servings": 1.0,
        "ingredients": [
            ("Jajko kurze (M/L)", 165),
            ("Passata pomidorowa / pomidory krojone", 220),
            ("Papryka czerwona", 100),
            ("Cebula biała / żółta", 60),
            ("Ser feta / sałatkowy", 35),
            ("Oliwa z oliwek extra virgin", 8),
            ("Chleb żytni razowy na zakwasie", 70),
            ("Czosnek", 5),
        ],
        "notes": (
            "1. Na oliwie podsmaż cebulę, czosnek i pokrojoną paprykę (5 min), dopraw kminem i słodką papryką.\n"
            "2. Wlej passatę pomidorową i odparuj sos przez 5 min aż zgęstnieje.\n"
            "3. Zrób 3 wgłębienia, wbij jajka, posyp fetą i duś pod przykryciem 4–5 min (białko ścięte, żółtko płynne).\n"
            "4. Podawaj z podpieczonym chlebem żytnim."
        ),
    },
    {
        "name": "Jajecznica maślana z awokado, pomidorkami i chlebem razowym",
        "base_servings": 1.0,
        "ingredients": [
            ("Jajko kurze (M/L)", 165),
            ("Białko jaja kurzego (płynne)", 70),
            ("Masło ekstra 82%", 8),
            ("Awokado", 70),
            ("Pomidorki koktajlowe", 100),
            ("Chleb żytni razowy na zakwasie", 105),
            ("Szczypiorek", 10),
        ],
        "notes": (
            "1. Roztrzep 3 całe jajka z 2 białkami i szczyptą soli.\n"
            "2. Na małym ogniu rozpuść masło, wlej jajka i powoli mieszaj silikonową łopatką (styl Gordona Ramsaya / Andy Cooks) aż będą kremowe.\n"
            "3. Podawaj na ciepłych grzankach z chleba razowego z plasterkami awokado, pomidorkami i szczypiorkiem."
        ),
    },
    {
        "name": "Kanapki proteinowe z serkiem wiejskim, wędzonym łososiem i jajkiem",
        "base_servings": 1.0,
        "ingredients": [
            ("Chleb graham / pełnoziarnisty", 105),
            ("Serek wiejski lekki", 150),
            ("Łosoś wędzony na zimno", 60),
            ("Jajko kurze (M/L)", 55),
            ("Ogórek świeży", 80),
            ("Szczypiorek", 10),
        ],
        "notes": (
            "1. Ugotuj jajko na miękko lub półtwardo (6,5–7 min) i podpiecz 3 kromki chleba graham.\n"
            "2. Rozłóż serek wiejski, plastry wędzonego łososia, pokrojone jajko i ogórka.\n"
            "3. Oprósz świeżo mielonym pieprzem i szczypiorkiem — idealne śniadanie w 8 minut."
        ),
    },
    {
        "name": "Kremowa owsianka proteinowa ze skyrem, bananem i masłem orzechowym",
        "base_servings": 1.0,
        "ingredients": [
            ("Płatki owsiane górskie", 75),
            ("Mleko 1,5%", 200),
            ("Skyr naturalny", 150),
            ("Odżywka białkowa WPC / WPI", 25),
            ("Banan (obrany)", 120),
            ("Masło orzechowe 100% (arachidowe)", 15),
        ],
        "notes": (
            "1. Zagotuj płatki owsiane w mleku z odrobiną wody i szczyptą cynamonu (ok. 5–6 min na małym ogniu).\n"
            "2. Zdejmij z ognia, wmieszaj odżywkę białkową i skyr — owsianka zrobi się aksamitna i gęsta.\n"
            "3. Na wierzchu ułóż pokrojonego banana i polej łyżką masła orzechowego."
        ),
    },
    {
        "name": "Nocna owsianka czekoladowa z borówkami i chia (Overnight Oats)",
        "base_servings": 1.0,
        "ingredients": [
            ("Płatki owsiane górskie", 70),
            ("Skyr naturalny", 150),
            ("Mleko 1,5%", 150),
            ("Odżywka białkowa WPC / WPI", 30),
            ("Kakao naturalne gorzkie", 8),
            ("Nasiona chia", 10),
            ("Borówki amerykańskie", 80),
        ],
        "notes": (
            "1. Wieczorem wymieszaj w słoiku płatki, mleko, skyr, odżywkę białkową, kakao i nasiona chia.\n"
            "2. Wstaw do lodówki na noc (minimum 4 godziny).\n"
            "3. Rano dorzuć garść borówek — śniadanie gotowe do zabrania w 10 sekund."
        ),
    },
    {
        "name": "Placuszki twarogowo-owsiane (Syrniki fit) z malinami",
        "base_servings": 1.0,
        "ingredients": [
            ("Twaróg chudy", 150),
            ("Jajko kurze (M/L)", 55),
            ("Płatki owsiane górskie", 50),
            ("Skyr naturalny", 100),
            ("Maliny (świeże/mrożone)", 100),
            ("Miód pszczeli", 12),
            ("Olej rzepakowy", 5),
        ],
        "notes": (
            "1. Zblenduj płatki owsiane na mąkę (lub użyj drobnych), wymieszaj widelcem z twarogiem, jajkiem i szczyptą proszku do pieczenia.\n"
            "2. Smaż małe placuszki na lekko natłuszczonej patelni na małym ogniu po 2–3 min z każdej strony.\n"
            "3. Podawaj ze skyrem, malinami i odrobiną miodu."
        ),
    },
    {
        "name": "Deser proteinowy Skyr Stracciatella z migdałami i malinami",
        "base_servings": 1.0,
        "ingredients": [
            ("Skyr naturalny", 250),
            ("Odżywka białkowa WPC / WPI", 25),
            ("Gorzka czekolada 70-85%", 15),
            ("Migdały", 15),
            ("Maliny (świeże/mrożone)", 100),
            ("Miód pszczeli", 8),
        ],
        "notes": (
            "1. Wymieszaj dokładnie skyr z odżywką białkową (waniliową lub śmietankową) na gładki krem.\n"
            "2. Posiekaj drobno gorzką czekoladę i migdały, wmieszaj w krem (zostaw trochę na wierzch).\n"
            "3. Udekoruj malinami i odrobiną miodu — szybki deser z >50 g białka."
        ),
    },
]


def seed_initial_recipes(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT value FROM settings WHERE key = 'recipes_seeded'").fetchone()
    if row and row["value"] == "1":
        return 0

    existing_names = {
        r["name"].strip().lower()
        for r in conn.execute("SELECT name FROM recipes").fetchall()
    }
    products_by_name = {
        r["name"].strip().lower(): int(r["id"])
        for r in conn.execute("SELECT id, name FROM products").fetchall()
    }

    now = datetime.now(timezone.utc).isoformat()
    inserted = 0

    for rec in SEED_RECIPES:
        if rec["name"].strip().lower() in existing_names:
            continue
        resolved: list[tuple[int, float]] = []
        for prod_name, grams in rec["ingredients"]:
            pid = products_by_name.get(prod_name.strip().lower())
            if pid is None:
                # Fallback substring match if user renamed slightly
                key = prod_name.split("(")[0].strip().lower()
                pid = next((v for k, v in products_by_name.items() if key in k), None)
            if pid is not None:
                resolved.append((pid, float(grams)))
        if len(resolved) < 2:
            continue

        cur = conn.execute(
            "INSERT INTO recipes (name, notes, base_servings, created_at) VALUES (?, ?, ?, ?)",
            (rec["name"], rec["notes"], float(rec["base_servings"]), now),
        )
        rec_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO recipe_ingredients (recipe_id, product_id, grams) VALUES (?, ?, ?)",
            [(rec_id, pid, g) for (pid, g) in resolved],
        )
        inserted += 1

    conn.execute(
        "INSERT INTO settings (key, value) VALUES ('recipes_seeded', '1') "
        "ON CONFLICT(key) DO UPDATE SET value = '1'"
    )
    return inserted
