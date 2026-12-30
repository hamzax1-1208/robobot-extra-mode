# Your own boss music (optional)

Put audio files in this folder and build the mod again. They replace the music of the last fights, only in Extra Mode.
The name of the file says which fight the song is for:

| File name | Fight |
|---|---|
| `haltmann` | President Haltmann 2.0 |
| `darkmatter` | Dark Matter Clone |
| `sectonia` | Sectonia Clone |
| `galacta` | Galacta Knight, first part |
| `galacta2` | Galacta Knight, second part |

Example: `galacta.mp3`. MP3, M4A, FLAC, WAV, WMA and other formats that Windows can play will work.
Fights without a song keep the game's own music. Songs are made as loud as the music they replace.

## Loops

A song plays to its end and then starts again. If you want it to jump back to a better place, for example from the
last chorus to the first one, add a file `loops.txt` with one line per song:

```
# name     cut   from-to       length
haltmann   0.25  203.0-213.5   145.424
```

- **cut**: seconds to leave out at the beginning
- **from-to**: where in the song the jump may happen, in seconds
- **length**: how far it jumps back, in seconds

The exact place is found by comparing the sound before and after the jump.

## The maker's own picks

These songs are not included. If you own them, name the files as shown and use these lines in `loops.txt`:

| Song | File name | Line in `loops.txt` |
|---|---|---|
| Vs Haltman 2.0 | `haltmann` | `haltmann 0.25 203.0-213.5 145.424` |
| Nightcore - Bad boy | `darkmatter` | `darkmatter 1.80 129.0-142.0 105.600` |
| Cider Girl - Saku | `sectonia` | `sectonia 0.74 177.6-190.0 174.356` |
| fripSide - only my railgun | `galacta` | `galacta 0.75 228.0-239.0 211.469` |
| Galacta Act 2 | `galacta2` | `galacta2 1.60 352.0-366.0 320.469` |

The numbers belong to one particular recording of each song. With another version, leave the line out.

Please don't upload songs you don't own the rights to.
