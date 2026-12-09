---
title: Serum
template: serum.html
description: Serum, the colorization format for dot matrix displays, with every Serum colorization, their authors and the PPUC Colorizing DMD editor.
kicker: Serum
heading: Serum colorizations
lead: Serum turns the single-colour dot matrix display of a pinball machine into full colour, game by game. Here you find every colorization, the people who make them, and the editor to make your own.
---
## What Serum is

Serum is a DMD colorization format created by David "ZeDrummer" Lafarge and now developed further by
[PPUC](https://github.com/PPUC/libserum). A colorization is made for
one game's ROM: Serum recognises each original frame as it arrives and shows it in the colours the
author chose.

That can be a simple recolouring of the original frames or a complete remaster: backgrounds behind the
original animations, sprites, colour rotations, up to 65,536 unique colours and HD frames drawn at full
resolution.

## Serum on PPUC/DMD

PPUC/DMD is fully capable of running Serum colorizations. On a real pinball machine it does this through a Raspberry Pi Zero 2W
plugged into the display's 40-pin header. On a virtual pinball machine, the colorization is applied by PC
software such as DMDExt, which sends the coloured frames to PPUC/DMD over USB.

Step-by-step guides in the docs:

- [Install a colorization on a real pinball machine](../firmware/rev3.md)
- [Set up PPUC/DMD for virtual pinball](../firmware/rev3.md)

## Make your own

PPUC Colorizing DMD is the main editor for Serum
colorizations. Load the frame dumps of a game, colour them in, and build on that with backgrounds,
sprites, dynamic zones, colour rotations and more. The finished file plays on PPUC/DMD, in a
real pinball machine or Visual Pinball environment.

Good to know: the editor is cross-platform and runs on Windows, macOS (Apple silicon) and Linux.
[Click here to download the latest editor](https://github.com/PPUC/PPUC-Colorizing-DMD/releases).

## Signed and licensed colorizations

The editor can sign the colorizations it exports with the author's own signature, so a signed file
always shows who made it and whether it was changed afterwards. Authors can also add a license to their
colorization.

Please read that license and respect the author's choices when you use their work. Serum colorizations
are made in people's free time and shared for free, as they are: the least we can ask is that you respect
that time. [Click here to read about licenses](https://github.com/PPUC/PPUC-Colorizing-DMD/blob/main/handbook/en/44-ppuc-colorization-license.md).

## Downloads

All colorizations will be available for download here, on ppucdmd.org, with the permission of their
authors. For now, each file is linked to VPUniverse.

Are you a colorization author? [Set up your profile](authors/edit.md): choose your avatar and banner, and
add a donation link.
