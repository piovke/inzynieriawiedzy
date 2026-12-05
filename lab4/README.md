# Projekt 4 – Radon w domach (próg 4 punkty, zestaw `k21`)

Rozwiązanie obejmuje **wyłącznie zadania za 4 punkty** (Zadania 1–4 z pliku `projekt4.pdf`): wczytywanie i walidację zestawu danych, modele hierarchiczne M0–M4 w PyMC, kontrolę predykcyjną a priori i a posteriori, porównanie parametryzacji scentrowanej i niescentrowanej, porównanie przez LOO po domach, predykcje dla hrabstw oraz ocenę na `test.csv`.

## Wymagania

- Python 3.11+ (projekt uruchomiono i zweryfikowano w Pythonie `3.13.1` z `pymc==6.4.0`, `arviz==1.3.0`, `matplotlib==3.11.2`, `numpy`, `pandas`, `scipy`).
- Instalacja brakujących pakietów:
  ```bash
  pip install pymc matplotlib numpy pandas scipy
  ```

## Uruchomienie

Z katalogu `lab4/` (z aktywnym środowiskiem `.venv`):

```powershell
# Windows PowerShell (zalecane ustawienie wątków BLAS jest też w kodzie przed importem numpy)
$env:OMP_NUM_THREADS = "1"
& "..\.venv\Scripts\python.exe" main.py zestawy/k21
```

Lub z domyślną ścieżką (`zestawy/k21`):

```bash
OMP_NUM_THREADS=1 python main.py zestawy/k21
```

Skrypt akceptuje jako opcjonalny argument ścieżkę do dowolnego katalogu z zestawem (np. `przyklad` albo `zestawy/k21`). Jeśli którykolwiek plik wejściowy ma błąd formatu lub spójności, program kończy się kodem `1` i wypisuje na `stderr` czytelny komunikat ze wskazaniem pliku oraz linii/kolumny lub ścieżki JSON.

## Pliki w projekcie

- `dane.py` – klasy `Opis`, `Hrabstwo`, `Hrabstwa`, `Pomiar`, `Pomiary`, `ZestawDanych`, walidacja wszystkich 6 plików zestawu, statystyki opisowe i wykresy Zadania 1 (`wykresy/zad1_dane.png`).
- `modele.py` – budowa modeli PyMC M0–M4 (`zbuduj_m0`–`zbuduj_m4`), próbkowanie NUTS, diagnostyki (`diagnostyki_nuts`), kontrola predykcyjna a priori (`kontrola_a_priori`, `wykresy/zad2_prior_predictive.png`).
- `analiza.py` – porównanie parametryzacji scentrowanej/niescentrowanej i wykres lejka (`wykresy/zad2_lejek.png`), wykres ściągania M1 vs M2 (`wykresy/zad2_sciaganie.png`), analiza uranu i zmiennych nachyleń (`wykresy/zad3_uran.png`), LOO po domach (`porownaj_loo`), kontrola a posteriori (`wykresy/zad4_ppc.png`), predykcje ryzyka w hrabstwach oraz ocena na `test.csv`.
- `main.py` – główny skrypt uruchamiający Zadania 1–4 i zapisujący podsumowanie liczbowe do `wyniki_k21.json` oraz wykresy w `wykresy/`.
- `raport_k21.pdf` – raport końcowy z wynikami, wykresami i komentarzami do Zadań 1–4.
- `CODE_MAP.md` – mapa wymagań z instrukcji `projekt4.pdf` na konkretne klasy, funkcje i numery linii w kodzie.
- `PYTANIA_PROWADZACY.md` – lista pytań kontrolnych prowadzącego wraz z odpowiedziami opartymi na kodzie i wynikach.
