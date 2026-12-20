# PoE2 Build Overlay

*[English](README.md) · Deutsch*

Portables Overlay für **Path of Exile 2**: Build-Link einfügen, das Tool holt sich
Passivbaum, Ascendancy, Gems und Ausrüstung und legt alles als halbtransparentes
Fenster über das Spiel – zum Nachbauen mit nur einem Monitor.

Unterstützte Seiten:

| Seite | Beispiel |
|---|---|
| poe-vault.com Guides | `https://www.poe-vault.com/poe2/witch/infernalist/spectre-build-guide` |
| poe-vault.com Build-Planer | `https://www.poe-vault.com/poe2/tools/build-planner?uid=...` |
| mobalytics.gg PoE 2 Builds | `https://mobalytics.gg/poe-2/builds/instant-snipe-machine-gun-ds-lily` |
| maxroll.gg Build-Guides | `https://maxroll.gg/poe2/build-guides/earthshatter-titan-build-guide` |
| maxroll.gg Planer | `https://maxroll.gg/poe2/planner/fd9tzg07` |

## Benutzung

1. `PoE2BuildOverlay.exe` irgendwohin kopieren (USB-Stick geht auch) und starten.
   Keine Installation – alles, was das Tool speichert, liegt im Ordner
   `PoE2BuildOverlay-data` neben der EXE.
2. **＋** klicken, Link einfügen, *Laden*.
3. In PoE2 unter *Optionen → Grafik* den Modus **Fenster-Vollbild**
   (Windowed Fullscreen) wählen. Im exklusiven Vollbild kann kein Programm
   über dem Spiel angezeigt werden.

### Reiter

- **Baum** – Karte des Passivbaums mit dem Pfad des Builds und darunter die
  Schritte in Reihenfolge: jeder Schritt endet an einem Notable/Keystone, die
  Zahl in Klammern sind die kleinen Knoten auf dem Weg (inkl. Attribut-Wahl
  wie `2×Str`). Der nächste Schritt ist gelb und auf der Karte rot markiert.
  Kästchen anklicken = erledigt (wird gespeichert). Klick auf einen Schritt
  zeigt die Stats und zentriert die Karte. Karte: ziehen = verschieben,
  Mausrad = Zoom. Oben steht die Ascendancy-Reihenfolge.
- **Gems** – Skills mit ihren Supports, je Gem-Set des Guides.
- **Gear** – Ausrüstung je Slot mit Mods, Runen/Sockeln und Anoints.
- **Notizen** – Texte des Guides (Mechanik, Rotation, Gearing …),
  Quest-Belohnungen, Hinweise des Autors.

**Klick auf einen Namen kopiert ihn:** Knoten in der Liste oder auf der Karte,
Gems und Supports, Itemnamen, Basistypen, Mods und Runen. Danach im Spiel mit
`Strg+V` in die Suche des Passivbaums oder der Truhe einfügen. Im Kompaktmodus
kopiert ein Klick auf den nächsten Schritt dessen Knoten.

Builds mit mehreren Varianten (z. B. *Budget* / *High Budget*) oder mehreren
Bäumen bekommen eine Auswahl oben.

**Respec-Stufen:** Speichert ein Planer Zwischenstände, ist jede Stufe ein
eigener Eintrag im Baum-Auswahlfeld – bei maxroll z. B. *Tree 1 – Stufe 1/3 …
Endstand (3/3)*. In den Notizen einer Stufe steht, welche Knoten vor der
nächsten zurückgenommen werden. Einzelne Bäume bei poe-vault und zusätzliche
Autor-Bäume bei mobalytics erscheinen dort ebenfalls. Weapon-Set-Passives
gelten gleichzeitig mit dem Hauptbaum (je nach Waffe) und bleiben deshalb in
der Hauptliste, markiert mit *[Waffenset 1]* / *[2]*. **⟳** lädt den Build neu, wenn der Guide
aktualisiert wurde (Fortschritt bleibt erhalten).

### Hotkeys (funktionieren auch, wenn das Spiel den Fokus hat)

| Taste | Funktion |
|---|---|
| `Strg+Shift+F1` | Overlay ein/aus |
| `Strg+Shift+F2` | Klicks durchlassen (Overlay sperren, damit Klicks ans Spiel gehen) |
| `Strg+Shift+F3` | Kompaktmodus: nur der nächste Schritt als schmale Leiste |
| `Strg+Shift+F4` | Nächsten Baum-Schritt abhaken |

Änderbar in `PoE2BuildOverlay-data/config.json` (`hotkeys`), ebenso Schriftgröße
und Deckkraft (**◐** schaltet die Deckkraft durch).

### Sprache

Standard ist Englisch. Der Knopf **EN/DE** in der Titelleiste schaltet auf
Deutsch um (oder `"language": "de"` in `config.json`). Bereits geladene Builds
wechseln die Sprache mit.

### Kommandozeile

```
PoE2BuildOverlay.exe --import <URL>
```
lädt einen Build ohne Fenster (Ergebnis in `PoE2BuildOverlay-data/import.log`).

## Wie es funktioniert

- **poe-vault**: Der Guide bettet den poe-vault Build-Planer ein. Das Tool liest
  die Planer-ID aus dem Guide und holt den Build über dieselbe Schnittstelle,
  die der Planer im Browser benutzt. Gem- und Knotennamen kommen aus den
  öffentlichen Spieldaten-Dateien, die auch der Planer lädt (einmal pro
  Spielversion, danach aus dem Cache).
- **mobalytics**: Die Seite wird in einem unsichtbaren, eingebetteten
  Edge-Fenster (WebView2, auf Windows 10/11 vorinstalliert) geöffnet – wie ein
  normaler Seitenbesuch – und der Build aus dem geladenen Seitenzustand
  gelesen. Dauert das länger als 15 Sekunden (z. B. wegen einer Browser-Prüfung),
  wird das Fenster sichtbar, damit man selbst weiterklicken kann.
- **maxroll**: Guides verweisen auf ihren Planer; das Tool lädt das
  öffentliche Planer-Profil. Der Planer speichert Items nur als interne IDs,
  deshalb setzt das Tool Itemnamen und Mod-Texte aus den Stat-Beschreibungen
  des Spiels (maxrolls öffentliche Spieldaten-Datei) und Basistyp-Namen aus
  den poe-vault-Daten zusammen. Werte, die das Spiel selbst nicht anzeigt,
  fallen weg.
- mobalytics speichert die gewählten Knoten ohne Reihenfolge. Das Tool baut
  daraus eine sinnvolle Reihenfolge: vom Startbereich aus über die gewählten
  Knoten zu den Prioritäts-Notables des Autors, danach die nächstgelegenen.

## Grenzen

- Ändern die Seiten ihren Aufbau, kann der Import brechen. poe-vaults
  Schnittstelle wird bei jedem Import automatisch neu gesucht, falls sie sich
  geändert hat.
- Manche mobalytics-Autoren pflegen den Baum nicht auf mobalytics, sondern
  verlinken ihn (steht dann unter *Notizen → Hinweise: Passivbaum*).
- Weapon-Set-Passives werden im Hauptbaum mit angezeigt.

## Aus dem Quellcode bauen

Benötigt Python 3.10+ (nur zum Bauen):

```
powershell -ExecutionPolicy Bypass -File build.ps1
```

Ergebnis: `dist\PoE2BuildOverlay.exe`. Zum Entwickeln ohne EXE:
`pip install pywebview` und `python overlay.py`.

Dateien: `overlay.py` (Fenster, Hotkeys), `i18n.py` (Texte EN/DE), `sources.py` (Import poe-vault /
mobalytics), `gamedata.py` (Gem- und Baumdaten), `webfetch.py` (eingebettetes
Edge), `maxroll.py` (maxroll-Import), `common.py` (Pfade, Konfiguration).
