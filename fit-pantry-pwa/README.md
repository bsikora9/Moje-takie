# FitPantry PWA — Makro, Lodówka, Zakupy i Trening

Lekka aplikacja webowa **mobile-first PWA** (Python FastAPI + SQLite/Turso + OLED Dark Mode) zaprojektowana pod **iPhone (Safari / Dodaj do ekranu początkowego)** i gotowa do wdrożenia w **100% darmowej chmurze bez karty kredytowej** (**Render Free + Turso**).

---

## Najważniejsze funkcje
1. **Baza produktów (177 polskich produktów na start)** + wyszukiwanie online w **Open Food Facts** (`cc=pl&lc=pl`, po nazwie i kodzie EAN) + skaner kodów kreskowych kamerą (`html5-qrcode`) + pełny CRUD.
2. **Dziennik „Dziś” i zapisane dania** — skalowanie porcji `gotuję ×N` (w tym `0` dla resztek / meal prep) vs `zjam sam ×M`, automatyczne odejmowanie ze stanu lodówki (z przywracaniem gramów przy usunięciu wpisu), „Kopiuj z wczoraj”, checklista codziennych suplementów.
3. **Inteligentna lista zakupów i Lodówka** — generator listy z zakresu dat, grupowanie działami, „Przenieś kupione do lodówki”, flagi „Zawsze na stanie” i „Zużyj szybko”.
4. **Silnik „Co zjeść z lodówki?”** — dopasowanie zapisanych przepisów (optymalny mnożnik + dodatek z lodówki), matematyczny kompozytor talerza (z limitem dostępnych gramów) + opcjonalny **Kucharz AI** (własny klucz Gemini API wpisywany w Ustawieniach).
5. **Treningi i Waga** — Siłownia (autocomplete ćwiczeń, podpowiedź „Ostatnio”, wykres 1RM/objętości), Basen, Ścianka, Własny; Waga ciała (`0.1 kg`) z **7-dniową średnią kroczącą** i zmianą tydzień do tygodnia.
6. **Prywatność w chmurze i Backup** — blokada 4-cyfrowym PIN-em (ustawiana od startu przez `APP_PIN`), eksport/import JSON (bez klucza AI i hasha PIN) oraz eksport kopii SQLite (`app.db`) działający także w trybie Turso.

---

## Darmowe wdrożenie w chmurze (Render Free + Turso — \$0, bez karty)

To najprostsza i w 100% darmowa konfiguracja z trwałymi danymi i automatycznym HTTPS (wymaganym pod skaner kodów kreskowych na iPhonie):

### Krok 1: Utwórz darmową bazę SQLite w chmurze (Turso)
1. Wejdź na **https://turso.tech** i załóż darmowe konto (logowanie przez GitHub — bez karty kredytowej).
2. Kliknij **Create Database**:
   - Nazwa: np. `fitpantry`
   - Region / Group: wybierz najbliższy w Europie (np. `fra` Frankfurt lub `waw` Warszawa).
3. Po utworzeniu bazy skopiuj z panelu dwie wartości:
   - **Database URL** (wygląda jak `libsql://fitpantry-twojnick.turso.io`),
   - kliknij **Create Token** (Read & Write, bez wygasania / Never expire) i skopiuj **Auth Token**.

### Krok 2: Wrzuć ten projekt na GitHub
Utwórz prywatne lub publiczne repozytorium na GitHubie i wrzuć do niego zawartość folderu `fitpantry-pwa` (np. `git init && git add . && git commit -m "Initial FitPantry" && git push`).

### Krok 3: Wdróż za darmo na Render.com
Projekt ma już gotowy plik **`render.yaml`** (`plan: free`, Frankfurt, Docker).
1. Wejdź na **https://render.com** i zaloguj się przez GitHub (bez karty kredytowej).
2. Kliknij **New + → Blueprint** i wybierz swoje repozytorium.
3. Render zapyta o 3 zmienne środowiskowe:
   - `TURSO_DATABASE_URL` → wklej adres `libsql://...` z Kroku 1,
   - `TURSO_AUTH_TOKEN` → wklej token z Kroku 1,
   - `APP_PIN` → wpisz swój 4-cyfrowy PIN (np. `1234`), żeby nikt obcy nie miał dostępu do Twojego URL.
4. Kliknij **Apply** i poczekaj ~2–3 minuty na zbudowanie kontenera.
5. Sprawdź `https://<twoja-apka>.onrender.com/api/health` — powinno zwrócić `{"status":"ok","storage":"turso"}`.

> **Wskazówka (usypianie Render Free):** darmowy Render usypia kontener po 15 minutach nieaktywności i budzi go przy pierwszym wejściu (~25–40 s). Twoje dane w Turso są w 100% bezpieczne. Jeśli chcesz, żeby apka reagowała natychmiast w ciągu dnia, możesz podpiąć darmowy ping na `/api/health` co 14 min (np. przez UptimeRobot lub cron-job.org).

---

## Dodanie na ekran początkowy iPhone’a (PWA)
1. Otwórz adres `https://<twoja-apka>.onrender.com` w **Safari** na iPhonie.
2. Stuknij ikonę **Udostępnij** (kwadrat ze strzałką w górę).
3. Wybierz **Dodaj do ekranu początkowego** → **Dodaj**.
4. Dzięki darmowemu HTTPS na Renderze skaner kodów kreskowych kamerą oraz Service Worker działają od razu.

---

## Alternatywy chmurowe (opcjonalne)
- **Fly.io (`fly.toml`):** region Warszawa (`waw`), trwały wolumen `/app/data` (wymaga podpięcia karty pod darmowy kredyt \$5/mies.).
- **Railway (`railway.toml`) / własny VPS (`docker-compose.yml`):** gotowe pliki znajdują się w repozytorium.

---

## Uruchomienie lokalne (Windows / testy)
Bez ustawionych zmiennych `TURSO_*` aplikacja automatycznie korzysta z lokalnego pliku `data/app.db`:
- Start lokalny: uruchom `run_local.bat` → `http://localhost:8000`
- Testy jednostkowe:
  ```powershell
  .\.venv\Scripts\pytest.exe -v
  ```
