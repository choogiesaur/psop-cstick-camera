# PSO Episode I & II Plus: C-stick camera

Turns the camera with the GameCube C-stick, and adds **Camera Sensitivity**
(Low, Normal, High, Very High) to the pause menu under Options.

- The C-stick turns the camera while you play. In menus, chat, shops and NPC
  conversations it moves the cursor as before.
- The setting is saved with your character, in bits the original game does not
  use, so the original game can still read the save.
- Not supported: split screen (the option is listed but has no effect).
- The new menu text is in English only.

For the USA v1.02 game (`GPOE8P`, Rev 2). The ISO used here has SHA-1
`0ff155311f4cc57951c03baeb1a8cc15de5fe1cd`.

No game files are included. You need your own copy of the game.

## Build from source

The patch is against [pso-decomp](https://github.com/zeroz41/pso-decomp) at
commit `52d1eb4b9c99527a138f750196748e759cd12f22`.

1. Clone pso-decomp, check out that commit and apply the patch:

       git checkout -b cstick-camera 52d1eb4b9c99527a138f750196748e759cd12f22
       git apply path/to/cstick-camera.patch

2. Set up the build with your own game files, as pso-decomp's README describes.
3. Make the disc image:

       python3 utils/insert_dol.py path/to/original.iso

   This writes `PSO_cstick_mod.iso` next to the original.

Build the image with that script rather than replacing the DOL by hand: it also
updates `movie.rel`, without which the intro and ending movies hang.

Setting `MOD_CSTICK_CAMERA` to 0 in `include/pso/camera/TCamZelda.h` builds the
original game again, byte for byte.

## Source files

`source/` holds complete copies of the changed files, laid out as in pso-decomp.
Copying them over a checkout of the commit above does the same as applying the
patch. On a newer commit, use the patch, since copying would undo later changes.

## Tuning

Turn speeds and the four sensitivity levels are constants near the top of
`src/pso/camera/TCamZelda.cpp`.

## License

The patch builds on pso-decomp, which is MIT licensed (see `LICENSE`).
*Phantasy Star Online* is a trademark of SEGA. This project is not affiliated
with or endorsed by SEGA or Nintendo.
