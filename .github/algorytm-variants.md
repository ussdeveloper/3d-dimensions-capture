# Metodologia

## Wariant S — „4 punkty + normalizacja”

1. **(Opcjonalnie) Undistort**  
    Jeśli masz kalibrację kamery, najpierw korygujesz dystorsję (zmniejszasz błędy proporcji).

2. **Wskazanie narożników**  
    Użytkownik zaznacza 4 punkty dokumentu w kolejności: TL (lewy-górny), TR (prawy-górny), BR (prawy-dolny), BL (lewy-dolny).  
    Jeśli kolejność nieznana, porządkujesz po centroidzie i kącie.

3. **Pomiary robocze**  
    Liczysz długości krawędzi: górnej, dolnej, lewej, prawej (w pikselach z obrazu).

4. **Normalizacja konturu**  
    - Ustal docelową szerokość \( W \) jako np. średnią lub maksimum z (górna, dolna).  
    - Ustal docelową wysokość \( H \) jako np. średnią lub maksimum z (lewa, prawa).  
    - **(Opcjonalnie mocniejsze ograniczenie)** Jeśli znasz proporcję (np. A4 → \( 1:\sqrt{2} \)) lub użytkownik ją wybierze, narzuć \( W:H \) zgodne z tą proporcją.

5. **Homografia**  
    Zbuduj odwzorowanie czworokąt → prostokąt o wymiarach \( (W, H) \) i wykonaj warp.

6. **(Opcjonalnie) Skala**  
    Poproś użytkownika o realną długość dłuższego boku (np. 297 mm) albo o format; z przekształconego obrazu odczytaj długość w pikselach i wylicz DPI / px-per-mm.

7. **Post-process**  
    Pad/crop, auto-rotacja (do 0/90/180/270°), kontrast/binaryzacja.

**Zaleta:** Bardzo stabilne i proste; Twoje „priory” (równoległość, równość przeciwległych boków) porządkują wynik.  
**Uwaga:** Bez kalibracji i bez znanego formatu proporcja to „najlepsze przybliżenie” ze zdjęcia, lecz zwykle wystarczająco dobre.

---

## Wariant M — „Rektyfikacja metryczna”

1. **Undistort → 4 narożniki**  
    Jak w wariancie S.

2. **Linie krawędzi**  
    Wyznacz cztery linie: górną, dolną, lewą, prawą (w geometrii rzutowej).

3. **Punkty zbiegu**  
    Z par równoległych krawędzi uzyskaj dwa punkty zbiegu \( v_x, v_y \).

4. **Linia horyzontu**  
    Linia w nieskończoności obrazu: \( l_\infty = v_x \times v_y \).

5. **Rektyfikacja projektowa (do afinicznej)**  
    Znajdź homografię \( H_r \), tak by \( H_r^{-\top} [0, 0, 1]^\top \sim l_\infty \). Usuwasz „żużel” projektowy.

6. **Rektyfikacja euklidesowa (metryczna)**  
    Wykorzystaj ortogonalność par kierunków (górne z dolnymi ⟂ lewe z prawymi) do wyznaczenia obrazu stożkowej w nieskończoności (IAC, \( \omega \)). Rozwiąż \( \omega \), faktoryzuj i uzyskaj \( H_e \), który przywraca metrykę (kąty 90°).

7. **Warp**  
    Zastosuj łącznie \( H = H_e H_r \) i otrzymaj obraz z zachowanymi prawdziwymi proporcjami (do skali).

8. **Skala**  
    Jak w wariancie S: jedna długość (mm) lub format → DPI/px-per-mm.

9. **Post-process**  
    Jak wyżej.

**Zaleta:** Proporcje i kąty są zgodne z geometrią sceny (poza skalą).  
**Wada:** Cięższa matematycznie; najlepiej działa z przyzwoitym kadrem i (jeśli możesz) po undistorcie.

---

## Wzory

### 1. Porządkowanie narożników

- **Centroid:**  
  \( \bar{x} = \frac{1}{4} \sum x_i, \quad \bar{y} = \frac{1}{4} \sum y_i \)
- **Kąty:**  
  \( \theta_i = \text{atan2}(y_i - \bar{y}, x_i - \bar{x}) \)  
  Sortuj po \( \theta \) (np. od \( -\pi \) do \( \pi \)) i przypisz TL, TR, BR, BL.

### 2. Długości krawędzi (w pikselach)

\[
w_\text{top} = \| p_\text{TR} - p_\text{TL} \|_2, \quad
w_\text{bot} = \| p_\text{BR} - p_\text{BL} \|_2
\]
\[
h_\text{left} = \| p_\text{BL} - p_\text{TL} \|_2, \quad
h_\text{right} = \| p_\text{BR} - p_\text{TR} \|_2
\]

### 3. Normalizacja konturu (wariant S)

\[
W = \text{agg}(w_\text{top}, w_\text{bot}), \quad
H = \text{agg}(h_\text{left}, h_\text{right})
\]

Gdzie \( \text{agg} \) to np. \( \max \) lub \( \frac{1}{2}(a + b) \).  
Jeśli znasz proporcję \( r = \frac{W}{H} \): narzuć \( W/H = r \) i dobierz skalę minimalizując \( |W - \text{agg}(\cdot)| + |H - \text{agg}(\cdot)| \).

---

### 4. Homografia z 4 punktów (DLT – szkic)

Masz korespondencje:  
\( p_i \leftrightarrow P_i, \, i = 1..4, \, P_i \in \{(0, 0, 1), (W, 0, 1), (W, H, 1), (0, H, 1)\} \).  
Szukasz macierzy \( H \) (3×3) określonej z dokładnością do skali:  
\( P_i \sim H p_i \).  
Standardowy DLT daje układ równań liniowych na wektor \( h \) (9 niewiadomych, z warunkiem skali).

---

### 5. Linie i punkty zbiegu (wariant M)

- **Linia przez punkty \( p, q \):**  
  \( l = p \times q \)
- **Punkt przecięcia linii \( l_1, l_2 \):**  
  \( v = l_1 \times l_2 \)
- **Punkty zbiegu:**  
  \( v_x = l_\text{top} \times l_\text{bot}, \quad v_y = l_\text{left} \times l_\text{right} \)
- **Linia w nieskończoności:**  
  \( l_\infty = v_x \times v_y \)

---

### 6. Rektyfikacja projektowa (do afinicznej)

Macierz:  
\[
H_r =
\begin{bmatrix}
1 & 0 & l_1 \\
0 & 1 & l_2 \\
0 & 0 & l_3
\end{bmatrix}
\]
Gdzie \( l_\infty = (l_1, l_2, l_3)^\top \). Następnie stosujesz warp \( H_r \).

---

### 7. Skala (mm ↔ px)

Załóż, że po rektyfikacji dłuższy bok ma długość \( L_\text{px} \) pikseli, a użytkownik podał długość realną \( L_\text{mm} \).  
- **px/mm:** \( s = \frac{L_\text{px}}{L_\text{mm}} \)  
- **DPI:** \( \text{DPI} = 25.4 \cdot s \)

---

### 8. Normalizacja konturu (Twoja reguła równości boków)

\[
W = \alpha \cdot \max(w_\text{top}, w_\text{bot}) + (1 - \alpha) \cdot \frac{w_\text{top} + w_\text{bot}}{2}
\]
\[
H = \beta \cdot \max(h_\text{left}, h_\text{right}) + (1 - \beta) \cdot \frac{h_\text{left} + h_\text{right}}{2}
\]

Gdzie \( \alpha, \beta \in [0, 1] \).  
Jeśli narzucasz znane ratio \( r = W/H \), minimalizujesz:  
\[
\min_{W, H > 0} \, |W/H - r| + \lambda (|W - \text{agg}(w)| + |H - \text{agg}(h)|)
\]
