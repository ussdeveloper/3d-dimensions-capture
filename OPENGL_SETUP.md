# OpenGL Setup Guide - 3D STL Preview

Ten przewodnik pomoże Ci skonfigurować OpenGL dla pełnej funkcjonalności 3D preview w aplikacji Image Rectifier & Ruler.

## ⚠️ Ważne

**STL export działa zawsze** - niezależnie od tego czy masz zainstalowany OpenGL czy nie. OpenGL jest potrzebny tylko do podglądu 3D.

## 🔧 Opcja 1: Instalacja PyOpenGL (Zalecana)

### Windows (PowerShell/Command Prompt):
```bash
pip install PyOpenGL PyOpenGL_accelerate
```

### Jeśli masz problemy z instalacją:
```bash
pip install --upgrade pip
pip install PyOpenGL==3.1.7
pip install PyOpenGL_accelerate==3.1.7
```

### Alternatywnie - pobierz ręcznie:
1. Idź na https://pypi.org/project/PyOpenGL/#files
2. Pobierz odpowiedni plik `.whl` dla Twojego systemu
3. Zainstaluj: `pip install ścieżka_do_pliku.whl`

## 🔧 Opcja 2: Aktualizacja sterowników graficznych

### NVIDIA:
- Pobierz najnowsze sterowniki z https://www.nvidia.com/drivers/
- Zainstaluj GeForce Experience dla automatycznych aktualizacji

### AMD:
- Pobierz AMD Software: Adrenalin Edition z https://www.amd.com/support

### Intel:
- Pobierz Intel Graphics Driver z https://www.intel.com/content/www/us/en/support/

## 🔧 Opcja 3: Microsoft Visual C++ Redistributable

Niektóre biblioteki OpenGL wymagają Microsoft Visual C++ Runtime:

1. Pobierz z https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist
2. Zainstaluj zarówno x64 jak i x86 wersje
3. Uruchom ponownie komputer

## 🧪 Test OpenGL

Aby sprawdzić czy OpenGL działa:

```python
# Uruchom w konsoli Python:
try:
    from OpenGL.GL import *
    print("OpenGL dostępny!")
    print(f"Wersja: {glGetString(GL_VERSION)}")
except ImportError:
    print("OpenGL niedostępny")
```

## 📦 Rozwiązywanie problemów

### Błąd: "OpenGL.GL.GLError"
- Zaktualizuj sterowniki graficzne
- Spróbuj uruchomić aplikację jako administrator
- Sprawdź czy inne aplikacje 3D działają

### Błąd: "DLL load failed"
- Zainstaluj Microsoft Visual C++ Redistributable
- Sprawdź czy masz 64-bit Python na 64-bit systemie

### Błąd: "No OpenGL context"
- Sprawdź czy karta graficzna obsługuje OpenGL 2.0+
- Na starszych komputerach spróbuj Mesa3D (software rendering)

## 🚀 Mesa3D (Software Rendering)

Jeśli masz starszą kartę graficzną, możesz użyć software rendering:

1. Pobierz Mesa3D z https://fdossena.com/?p=mesa/index.frag
2. Skopiuj `opengl32.dll` do folderu z aplikacją
3. Uruchom aplikację

**Uwaga:** Software rendering będzie wolniejszy, ale zapewni kompatybilność.

## ✅ Weryfikacja

Po instalacji uruchom aplikację. Jeśli OpenGL działa prawidłowo, zobaczysz:
- ✅ "OpenGL available - 3D preview enabled" w konsoli
- Pełnoprawny 3D preview w oknie STL Preview
- Możliwość obracania i skalowania modelu 3D

Jeśli nadal widzisz problemy, STL export będzie działał normalnie, ale preview będzie tekstowy.

## 📞 Pomoc

Jeśli żadna z opcji nie działa:
1. Sprawdź specyfikację karty graficznej (dxdiag.exe)
2. Sprawdź czy inne aplikacje 3D działają (np. Blender, games)
3. Rozważ użycie starszej wersji aplikacji bez OpenGL

**Pamiętaj:** Eksport STL działa zawsze - to najważniejsza funkcja!