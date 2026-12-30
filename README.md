# Extra Mode for Kirby: Planet Robobot

A fan-made mod that adds an **Extra Mode** to Story Mode: stronger enemies, "2.0" bosses, a longer row of last fights,
its own save data and its own look. It also adds a complete Turkish translation.

Made by **KasumiZX1** for the 3DS emulator [Azahar](https://azahar-emu.org/).

![The last fights of Extra Mode: President Haltmann 2.0, Dark Matter Clone, Sectonia Clone, Galacta Knight, Star Dream and Star Dream Soul OS](docs/last-fights.jpg)

> **There are no game files here.** This is a kit: it builds the mod on your own computer from **your own copy** of the game.

- [What it adds](#what-it-adds)
- [How to build and install it](#how-to-build-and-install-it)
- [Your own boss music](#your-own-boss-music)
- [Questions and problems](#questions-and-problems)
- [For modders](#for-modders)

## What it adds

<img src="docs/question.png" align="right" width="300" alt="The question in the menu: Which story will you play? Story 32%, Extra 45%">

Press **Story Mode** and choose between **Story** and **Extra**. Extra Mode is open from the start and has its own save data.

**Harder**
- Every boss comes in its strongest version (Clanky Woods 2.0, Susie 2.0, Dedede Clone 2.0 and so on), and the mid-bosses are stronger too
- 985 stronger enemies and 172 additional ones
- Area 6 goes on after Mecha Knight+: President Haltmann 2.0, Dark Matter Clone, Sectonia Clone and Galacta Knight, one after the other
- Area 7 ends with Star Dream Soul OS

**But fair**
- Kirby keeps his full health
- Maxim Tomatoes in front of every boss door, in the last fights, and instead of the energy drinks in the stages
- If you lose a life in the last fights, you go back to the fight you had reached

**A new look, only in Extra Mode**
- White and gold Robobot Armor and Halberd
- Gold Code Cubes, crystal Point Stars, golden 1-Ups
- "EX" in the names of areas and stages, and a medal of its own when you finish it

**In both stories**
- Your lives and stars are still there when you come back to the game
- Turkish as a new language: choose a file, press the wrench, then **Language / Dil**

The original story, Meta Knightmare Returns and the Arenas stay as they were.

![Bosses in Story and in Extra Mode](docs/bosses.jpg)

<details>
<summary>More pictures</summary>

![Gold Code Cubes and EX titles](docs/cubes-and-titles.jpg)
![White Robobot Armor, white Halberd and the EX medal](docs/armor-and-medal.jpg)
![The game in Turkish](docs/turkish.jpg)

</details>

## How to build and install it

You need:

- **Windows 10 or 11**, 64-bit
- **your own copy of the game** as a decrypted `.cci` or `.3ds` file, without an update or another mod in it
- **Python** 3.12, 3.13, 3.14 or 3.15, 64-bit, from [python.org](https://www.python.org/downloads/windows/)
- **Azahar** (tested with version 2127.1.1)

Then:

1. Download this page's files (green button **Code**, then **Download ZIP**) and unpack them.
2. Drag your game file onto **`Build the mod.bat`**. The first time, it also downloads three Python packages.
   After one to three minutes, the finished mod is in the folder `mod\0004000000183600`.
3. In Azahar, right-click the game and choose **Open**, then **Mods Location**.
   Copy the two folders `exefs` and `romfs` in there.
4. Start the game, press **Story Mode** and choose **Extra**.

Back up your save data first, as with any mod: right-click the game, **Open**, **Save Data Location**.

**To remove the mod**, delete the two folders again. Your normal story goes on as before.

## Your own boss music

The last fights play the game's own music. If you want other songs there, put them into the folder `songs` and build the mod again.
[songs/README.md](songs/README.md) shows how, and which songs the maker picked.

## Questions and problems

**Does it work with my copy of the game?**
The kit checks that and tells you. It knows the game with the title ID `0004000000183600`, whose program contains all nine languages.
Copies from other regions have not been tried. If yours does not work, please open an issue with the checksum from the message.

**Does it work on a real 3DS?**
Nobody has tried it yet. It was made and tested in Azahar only.

**Windows warns me about the start file.**
Windows does that with files from the internet. `Build the mod.bat` is a short text file, so you can open it with the editor and read
what it does. To start it anyway, choose **Run**, or **More info** and then **Run anyway**.

**Does it change anything on my computer?**
No. Everything stays inside this folder, your game file is only read, and nothing is sent anywhere.
You can delete the folder `work` at any time.

**The build says that some files are different from the tested build.**
That happens with other versions of the Windows fonts or Python packages, and the mod should still work.
If something looks wrong in the game, please open an issue and add the text from the window.

**I found a mistake in the Turkish texts.**
They are in the folder `turkish`, one line per text. Corrections are welcome.

## For modders

The mod needs no changes to the original story files, because Extra Mode has its own copies:

- `exefs/code.ips`, 3.5 KB, adds the new code to the game's program. While Extra Mode is on, it opens the maps in `map/StpX`
  and the pictures, models, texts and music in folders with an `e` as the third letter (`gfe`, `lye`, `mse`, `ptel`, `sne`).
  The source is the assembler text in [tools/patch_code.py](tools/patch_code.py), with comments.
- `mint/Etc.bin.cmp` holds the menu scripts, with the two new questions.
- The rest are the maps, texts, pictures, fonts and models themselves. Scripts make all of them from the files of the game.

[tools/README.md](tools/README.md) says what each script does, how to check a build, and what we learned about the game on the way.

## Licence

The scripts and the translation in this repository are free to use under the [MIT licence](LICENSE).
That covers only the work in this repository, not the game and not the mod built from it: please don't upload the finished mod,
because it contains files of the game.

This is an unofficial fan project. It is not connected to Nintendo or HAL Laboratory and not approved by them.
Kirby: Planet Robobot © 2016 HAL Laboratory, Inc. / Nintendo.
