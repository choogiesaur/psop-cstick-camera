# PSO Episode I & II Plus: C-stick camera

A patch for the GameCube game that turns the camera with the C-stick in the
field. The C-stick still works as before in menus. **Options > Camera
Sensitivity** sets the turning speed.

<p align="center">
  <a href="https://www.youtube.com/watch?v=5_AZUwOjOJw" target="_blank">
    <img src="https://youtube.com" alt="Phantasy Star Online: Plus - C-Stick Camera Mod (Youtube)" width="600" />
  </a>
</p>


## You need

- Your own disc image of the USA v1.02 game (`GPOE8P`, Rev 2), as an unmodified
  `.iso` or `.gcm` with SHA-1 `0ff155311f4cc57951c03baeb1a8cc15de5fe1cd`
- [xdelta3](https://github.com/jmacd/xdelta), or another tool that applies
  `.xdelta` patches

## Patch

    xdelta3 -d -s original.iso cstick-camera.xdelta PSO_cstick_mod.iso

In a graphical patcher, choose your disc image as the original file and
`cstick-camera.xdelta` as the patch.

The patched image has SHA-1 `d7c92e582d5a55226870b555095d6c4b14afbab7`. A
"checksum mismatch" error means your disc image is not the one listed above.

## Source

https://github.com/choogiesaur/pso-decomp/tree/c-stick-camera
