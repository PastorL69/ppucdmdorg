---
title: Serum
template: serum.html
description: Serum, the colorization format for dot matrix displays, with every Serum colorization, their authors and the PPUC Colorizing DMD editor.
kicker: Serum
heading: Serum colorizations
lead: Serum turns the single-colour dot matrix display of a pinball machine into full colour, game by game. Here you find every colorization, the people who make them, and the editor to make your own.
---
## What Serum is

Serum is the colorization format created by David "ZeDrummer" Lafarge and now developed further by
[PPUC](https://ppuc.org), the open-source Pinball Power-Up Controller project. A colorization is made for
one game's ROM: the machine keeps driving its display exactly as before, and Serum recognises each frame
as it arrives and shows it in the colours its author chose.

That can be a few well-placed accents or a complete remaster: backgrounds behind the original
animations, sprites, colour rotations and, in Serum v2, up to 65,536 colours and HD frames with twice the
resolution of the original display.

## Serum on PPUC/DMD

PPUC/DMD plays Serum v1 and v2 colorizations. On a real pinball machine it does this on the display
itself, with the optional Raspberry Pi Zero 2W plugged into its 40-pin header. On a virtual pinball
machine, the colorization is applied by the PC software, such as DMDExt, and PPUC/DMD shows the result.

How to install a colorization on PPUC/DMD will be explained step by step in the [docs](../firmware/index.md).

## Make your own

[PPUC Colorizing DMD](https://github.com/PPUC/PPUC-Colorizing-DMD) is the editor for Serum colorizations.
It turns frame dumps of a game into colorized frames, with backgrounds, sprites, dynamic zones, colour
rotations and PUP scenes, and writes the files that libserum plays on a machine, in Visual Pinball or in
PPUC. It runs on Windows, macOS (Apple silicon) and Linux, and opens projects of the original Win32
ColorizingDMD editor.

The handbook is built into the editor (Help, then Handbook, or F1). The video tutorials by
[Dtatane](authors/dtatane.md) for the original editor still explain the concepts.

## Signed colorizations

The editor can sign the colorizations it exports with the author's own key. libserum checks that
signature offline, and tells players when a file was changed after its author signed it. The key belongs
to the author's GitHub account through a certificate from
[PPUC](https://github.com/PPUC/colorization-signing), so a signed file always shows who made it.

## Downloads

All colorizations will be available for download here, on ppucdmd.org, with the permission of their
authors. Until a file is online, its entry shows *Coming soon*.

Are you a colorization author? [Set up your profile](authors/edit.md): choose your avatar and banner, and
add a donation link.
