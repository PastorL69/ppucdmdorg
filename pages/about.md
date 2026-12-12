---
title: About
template: story.html
description: What PPUC/DMD is, how it relates to the open-source PPUC project, and the story from Serum and ZeDMD to the all-in-one board.
kicker: About
heading: PPUC/DMD
lead: "It started in 2023 with one goal: get Serum running on real pinball machines, and make it easy to approach for users and colorizers alike. Using the latest technology, the aim was a great performing device with no drawbacks."

# The people behind it. `photo` (optional) is a square picture in pages/img/about/, shown in black and
# white; without one, a profile silhouette is shown. `author` (optional) is their id in data/serum.yml:
# the card then links to their profile page.
intro_title: The project
people:
  - name: Markus
    author: mk47
    photo: img/about/markus.webp
    role: Developer
    text: Started the PPUC project. Maintains ZeDMD, libserum, dmdreader and a lot more.
  - name: Jan
    author: pastor
    photo: img/about/jan.webp
    role: Product
    text: Runs Jan's Pinball Mods. PCB design, testing, dmdreader development and Serum author.
  - name: Andrew
    author: andrew
    photo: img/about/andrew.webp
    role: Product
    text: Runs Retrocity. Full system testing, research, signal dumping and avid DMD lover.

# How the open-source PPUC project and the PPUC/DMD product relate: two cards side by side.
relation_title: Open source and the product
relation:
  - kicker: The open-source project
    text: PPUC, the Pinball Power-Up Controller project, is an open-source hobby and DIY project started by Markus Kalkbrenner. It maintains ZeDMD, libserum and dmdreader, the libraries PPUC/DMD is built on, but also software to drive real pinball machines with custom hardware.
  - kicker: The product
    text: PPUC/DMD as a product is driven by Jan and Andrew. At the time of writing displays are only sold by them, guaranteeing proper support. As soon as PPUC/DMD is well established, the hardware design will be open-sourced, together with a free downloadable image.

# The key moments: a date bar with one large panel per moment. `image` is a photo in pages/img/story/
# (4:3, cropped to fit) or any picture of the site; `fit: contain` shows the whole picture instead, for
# screenshots and wide pictures. `images` (a list, instead of `image`) stacks several pictures top to
# bottom. `text` may contain HTML, such as a link.
moments_title: The storyline of PPUC/DMD
moments:
  - date: December 2022
    title: Serum and ZeDMD
    text: With virtual pinball in mind, David "ZeDrummer" Lafarge creates <a href="https://github.com/PPUC/ZeDMD">ZeDMD</a> and the Serum colorization format, with PPUC founder Markus contributing to both projects from the start.
    image: img/story/00-serum-zedmd.webp
  - date: November 2023
    title: Real pinball
    text: Markus and Jan start talking about Serum for real pins. Both already know of <a href="https://pinside.com/pinball/forum/topic/dmd-serum-for-real-pins">AlphaDMD</a>, at the time the only project able to run Serum on a real machine, but far from user friendly. As the screenshot shows, Markus is tied up with other projects at the time, so an improved variant of Serum for real pins is put on hold for now.
    image: img/story/01-first-message.webp
    fit: contain
  - date: December 2023
    title: ZeDMD gets a new home
    text: After many contributions from Markus, David hands the ZeDMD project over to PPUC for further development. From here on, ZeDMD is maintained within the PPUC organization.
    image: img/story/02-zedmd-logo.webp
    fit: contain
  - date: March 2025
    title: Building AlphaDMD from scratch
    text: The <a href="https://pinside.com/pinball/forum/topic/dmd-serum-for-real-pins">AlphaDMD</a> project goes quiet, but the essential parts of its schematics were shared. Building on those, Jan learns hardware design and puts together a replica board, which motivates Markus to pick up software development and work on an improved version.
    image: img/story/03-alphadmd-built.webp
  - date: July 2025
    title: REV 1 - The Supporter Edition
    text: <a href="https://pinside.com/pinball/forum/topic/dmd-serum-for-real-pins">AlphaDMD</a> sends the RGB panel data from the Pi, which causes all sorts of issues. The new approach uses an ESP32-S3 as a ZeDMD to do this instead. Around this time Markus also takes over <a href="https://github.com/PPUC/dmdreader#project-credits">dmdreader</a> development. Unfortunately, only Stern SAM and SPIKE 1 are supported.
    image: img/story/07-rev1-installed.webp
  - date: November 2025
    title: REV 2 - RP2354B
    text: 'Out of nowhere, <a href="https://github.com/PPUC/ZeDMD/pull/100">Cpasjuste</a> ports ZeDMD to the Pico. Jan sees an opportunity: what if the Pico that already reads the DMD signal through <a href="https://github.com/PPUC/dmdreader">dmdreader</a> could drive the RGB panel too? A difficult task, but Jan quickly creates a PCB, making REV 2 official. From here on it is up to Markus to figure out the software complexity.'
    image: img/story/10-rev2-installed.webp
  - date: December 2025
    title: Every system
    text: Around the same time Andrew from Retrocity joins the project. He provides extensive user experience ideas and DMD signal dumps from a wide range of manufacturers, allowing Jan and Markus to add support for Data East, Capcom, Gottlieb, Alvin G., Homepin, Sega and more.
    image: img/story/14-retrocity.webp
  - date: May 2026
    title: All in one
    text: The all-in-one prototype puts everything on one board. It also gets a set of 3-pin headers for ARGB support. Years ago, Markus and Jan talked about Serum colorizations also sending out LED strip data. After several tests pushing the RP2354B to its limits, that turns out to easily be possible.
    image: img/story/15-all-in-one-argb.webp
  - date: November 2026
    title: REV 3 - Finale
    text: Built around the Pi Zero 2W and RP2354B, the REV 3 is designed specifically for Serum colorizations. Looking back, both Markus and Jan agree that the goal of the project has now been achieved.
    images:
      - assets/img/hero/ppucdmd.webp
      - img/story/16-rev3-back.webp
    fit: contain
---
PPUC/DMD is a full-colour replacement dot matrix display for real pinball machines. Even without
colorizations it works as a regular display on a wide range of DMD systems: WPC & WPC95, Data East, Sega,
Stern Whitestar, SAM, SPIKE 1, Capcom, Gottlieb/Premier, Alvin G. & Co, Homepin, Spinball, Sleic/Petaco and
Dotmation. The display also works in a
virtual pinball environment over USB, leveraging [ZeDMD](https://github.com/PPUC/ZeDMD).

PPUC/DMD uses libraries maintained by [PPUC](https://ppuc.org), the open-source Pinball Power-Up
Controller project.
