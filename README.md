# The Great Ace Attorney Chronicles – Nederlandse vertaling

Een onofficiële Nederlandse fanvertaling van **The Great Ace Attorney Chronicles** voor de Nintendo Switch.

**Vertaald:**
- alle dialogen van beide spellen (Adventures en Resolve)
- alle menu's en de interface
- de 8 Escapades
- de extra's: Onderscheidingen, Kleermaker, Galerij, Auditorium en de speciale filmpjes
- de uitroepen in beeld en geluid ("Protest!", "Wacht even!", "Pak aan!")

De aftiteling is Engels gebleven.

> **Disclaimer:** dit is een onofficieel, niet-commercieel fanproject. Het is niet verbonden aan Capcom en wordt niet door Capcom gesteund.
> De vertaler heeft **geen enkele rechten** op The Great Ace Attorney Chronicles of op de inhoud ervan. **Alle rechten liggen bij Capcom.**
> The Great Ace Attorney, Ace Attorney en alle bijbehorende namen, personages, teksten, beelden en geluiden zijn eigendom van Capcom Co., Ltd.
> Je hebt je **eigen, legaal gekochte** exemplaar van het spel nodig. Hier staat geen spel en ook geen sleutels.

## Installeren

Download **`Nederlands-romfs.zip`** via [Releases](../../releases) en pak het uit. Je krijgt een map `romfs`.

Gemaakt voor de Amerikaanse/Europese versie **1.0.0** (title ID `010036E00FB20000`).

### Emulator (Eden, Yuzu, Sudachi, Citron, enz.)
1. Klik in de spellijst met rechts op het spel (op Android: houd het spel ingedrukt) en kies **Open Mod Data Location** / **Mods**.
2. Maak daar een map aan, bijvoorbeeld `Nederlands`.
3. Zet de map `romfs` in die map:
   ```
   .../load/010036E00FB20000/Nederlands/romfs/...
   ```
4. Controleer bij de eigenschappen van het spel (Add-ons) of **Nederlands** aangevinkt staat.
5. Zet in het spel de taal op **English**. De Nederlandse tekst vervangt de Engelse.

### Echte Switch (Atmosphère)
Zet de map `romfs` op de SD-kaart in:
```
/atmosphere/contents/010036E00FB20000/romfs/
```

## Zelf bouwen of verbeteren

De vertaling staat als gewone tekst in `translation/*/nl.tsv`: één regel per tekstvak, met het id en daarna de Nederlandse tekst.
In `translation/woordenlijst.md` staan de vaste termen en de manier van praten per personage.

Met de scripts in `tools/` (Python 3) controleer en bouw je de mod. Daarvoor heb je de uitgepakte `romfs` van je eigen spel nodig, in `extracted/romfs/`:

```
python3 tools/build.py BB_sce00_eng --check   # controleren (regellengte, tags)
python3 tools/build.py BB_sce00_eng           # bouwen naar mod/Nederlands/romfs
python3 tools/verify_mod.py                   # alles nalopen
```

Fouten of rare zinnen gevonden? Open een issue.

## Lettertypen
`tools/fonts/` bevat Great Vibes en Manufacturing Consent. Beide vallen onder de SIL Open Font License. Ze worden alleen gebruikt om de breedte van tekst te berekenen.
