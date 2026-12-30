# The scripts

`build.py` in the main folder takes the needed files out of the game (`gamefile.py`), converts your songs (`music.py`) and then
starts `make_mod.py`, which calls all the others. Its parts run side by side and do not depend on each other.
Finished pictures and packed files are kept in `work/cache`, so a second build is quicker.

## After a change

Build the mod again, then check it from the main folder:

```
work\python\Scripts\python tools\verify.py
work\python\Scripts\python tools\turkish.py
work\python\Scripts\python -m pip install capstone
work\python\Scripts\python tools\check_patch.py
```

- `verify.py` compares every file of the mod with the original it was made from and lists everything that should not have changed.
  It also checks the places of the additional enemies.
- `turkish.py` checks the translation: missing texts, wrong control codes, unknown letters, lines that are too wide.
  About a hundred remarks about the width are normal: those texts are wider than in the official versions and still fit into their boxes.
- `check_patch.py` disassembles the finished program patch and compares every jump and address with the source (`-v` prints all of it).

`tested.sha256` holds the checksums of the build that was tested in the game. After a change, the build says how many files are different now.

## Which script does what

| Part | Scripts |
|---|---|
| Program | `patch_code.py` (source and assembler of the patch) |
| Menu | `menu_script.py` (the two questions, the EX medal), `menu_text.py` (their texts in 9 languages), `medal.py` |
| Maps | `build_extra.py` (levels of the enemies), `more.py` (additional enemies), `tomato.py` (Maxim Tomatoes) |
| Looks | `gold.py` (Code Cubes), `items.py` (stars, 1-Ups, credits), `armor.py` (Robobot Armor), `titles.py` ("EX" in the names), `credit.py` (the maker's name) |
| Turkish texts | `turkish.py`, `trcode.py` (control codes), `boxes.py` (does a text fit into its box?), `trfonts.py` (Ğ, İ, Ş and so on for the game's fonts); the texts are in the folder `turkish` |
| Turkish pictures | `trpics.py` (one job per picture), `picbuild.py`, `trbank.py`, `langpics.py`, `models.py`; lettering: `style.py`, `btn.py`, `signs.py`, `comic.py`, `serif.py`, `arcs.py`, `geo.py`, `rim.py` |
| Music | `music.py`, `tune.py`, `decode.ps1` (any audio file to WAV), `cstm.cs` (WAV to the game's format) |

And for the file formats of the game:

| Format | Scripts |
|---|---|
| Compressed files (`.cmp`, LZ11) | `lz.py` packs, `kpr.py` unpacks |
| Maps and data trees (XBIN with YAML) | `kpr.py`, `xyml.py` |
| Which files a room loads (`fdg/Archive.dat`) | `fdg.py` |
| Scripts (Mint 1.1.3) | `mint.py` |
| Texts (`.msbt`) | `msbt.py`, `txtdump.py` |
| 2D layouts and pictures (`.arc`, `.bclyt`, `.bclim`) | `darc.py`, `clyt.py`, `clim.py`, `pic.py` |
| Models and textures (`.bch`) | `bch.py`, `verts.py` |
| Fonts (`.bcfnt`) | `bcfnt.py`, `fontlook.py` |
| Music (`.bcstm`) | `cstm.py`, `cstm.cs` |

## What we learned about the game

- **Some enemies freeze the game at level 3.** Poppy Bros. Jr. and Gabon pause "3 minus level" times while waiting, so at level 3 their
  script never pauses. `build_extra.py` keeps them below that. Others read past the end of a table when their level is too high (`CAP`).
- **A boss that is beaten far outside of the arena freezes the original game.** The camera swings to him, and a drawing loop compares
  signed numbers as unsigned ones. Only the Dark Matter Clone flies that far. The patch corrects four jumps.
- **The game's own condition `:EXFlag:`** for loading files is also true in EX stages and in one room of the normal story (map 0xf2).
  Use it only to add files, never to replace one.
- **The arena of Star Dream Soul OS is a real circle** with a radius of 8.2 blocks around x = 432. Kirby can only reach items at 432 − 131 and 432 + 131.
- **The game breaks every line that is wider than its text box**, even inside a word.
- **A loop in a music file** can only start at the beginning of a block, every 14336 samples.
- **Keystone** turns a conditional call to a label (`blne name`) into a jump to itself. Branch around the call instead. `check_patch.py` finds this.
