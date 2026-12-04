---
title: About
template: story.html
description: What PPUC/DMD is, how it relates to the open-source PPUC project, and the story from Serum and ZeDMD to the all-in-one board.
kicker: About
heading: About PPUC/DMD
lead: "It all started in 2023 with one goal: get Serum running on real pinball machines, and make it easy to approach for users and colorizers alike. Using the latest technology, the aim was a great performing device with no drawbacks."

# The people behind it. `photo` (optional) is a square picture in pages/img/about/, shown in black and
# white; without one, a profile silhouette is shown.
intro_title: The project
people:
  - name: Jan Vos
    photo: img/about/jan.webp
    role: PPUC/DMD · Product
    text: PCB design, testing, dmdreader development and Serum author of 6 titles.
  - name: Markus Kalkbrenner
    photo: img/about/markus.webp
    role: PPUC · Founder
    text: Started the PPUC project. Maintains ZeDMD, libserum, dmdreader and a lot more.

# How the open-source PPUC project and the PPUC/DMD product relate: two cards side by side.
relation_title: Open source and the product
relation:
  - kicker: The open-source project
    text: PPUC, the Pinball Power-Up Controller project, is an open-source hobby and DIY project started by Markus Kalkbrenner. It covers many different parts of pinball machines. Among other things, it maintains ZeDMD, libserum and dmdreader, the libraries PPUC/DMD is built on.
  - kicker: The product
    text: PPUC/DMD as a product is driven by Jan Vos. The displays are sold by independent distributors, which are not necessarily part of the PPUC project. In the not too distant future, once PPUC/DMD is well established, its software and hardware design will be open-sourced to the public.

# The key moments: a date bar with one large panel per moment. `image` is a photo in pages/img/story/
# (4:3, cropped to fit) or any picture of the site; `fit: contain` shows the whole picture instead, for
# screenshots and wide pictures. `text` may contain HTML, such as a link.
moments_title: The storyline of PPUC/DMD
moments:
  - date: December 2022
    title: Serum and ZeDMD
    text: David "ZeDrummer" Lafarge creates <a href="https://github.com/PPUC/ZeDMD">ZeDMD</a> and the Serum colorization format, with Markus contributing to ZeDMD and <a href="https://github.com/PPUC/libserum">libserum</a> from the start.
    image: img/story/00-serum-zedmd.webp
  - date: November 2023
    title: Real pinball
    text: Markus and Jan start talking about Serum for real pins. Both already know <a href="https://pinside.com/pinball/forum/topic/dmd-serum-for-real-pins">AlphaDMD</a>, at the time the only project able to run Serum on a real machine, but far from user friendly. As the screenshot shows, Markus is tied up with other projects at the time, so an improved variant of Serum for real pins is put on hold for now.
    image: img/story/01-first-message.webp
    fit: contain
  - date: December 2023
    title: ZeDMD gets a new home
    text: After many contributions from Markus, David hands the ZeDMD project over to PPUC for further development. From here on, ZeDMD is maintained within the PPUC organization, and later becomes a key building block of PPUC/DMD.
    image: img/story/02-zedmd-logo.webp
    fit: contain
  - date: March 2025
    title: Building AlphaDMD from scratch
    text: The <a href="https://pinside.com/pinball/forum/topic/dmd-serum-for-real-pins">AlphaDMD</a> project goes quiet, but the essential parts of its schematics were shared. Building on those, Jan learns hardware design and puts together a first board, which motivates Markus to pick up development and build an improved version.
    image: img/story/03-alphadmd-built.webp
  - date: July 2025
    title: REV 1 - The Supporter Edition
    text: <a href="https://pinside.com/pinball/forum/topic/dmd-serum-for-real-pins">AlphaDMD</a> sends the RGB panel data from the Pi, which causes issues. The easy fix is ZeDMD on an ESP32-S3 driving the RGB panel instead. Along with many software changes to make it more user friendly, that board becomes the Supporter Edition. Around this time Markus also takes over <a href="https://github.com/PPUC/dmdreader#project-credits">dmdreader</a> development. At that point only Stern SAM and SPIKE 1 are supported.
    image: img/story/07-supporter-rev1a.webp
  - date: November 2025
    title: REV 2
    text: 'Out of nowhere, our friend <a href="https://github.com/PPUC/ZeDMD/pull/100">Cpasjuste</a> ports ZeDMD to the Pico, and Jan sees a chance: what if the Pico that already reads the DMD signal through <a href="https://github.com/PPUC/dmdreader">dmdreader</a> could drive the RGB panel at the same time? It sounds like a dream, but Jan quickly creates a board, and REV 2 is born. Jan has high hopes that Markus can make dmdreader and ZeDMD work together on the new RP2354B. At this point, the ESP32-S3 is removed from the design entirely.'
    image: img/story/10-rev2-bare.webp
  - date: December 2025
    title: Every system
    text: What first seemed a dream with REV 2 became a reality. Andrew from Retrocity has already shown great interest in the project and offers to help. Andrew provides DMD signal dumps from a wide range of manufacturers, allowing Jan and Markus to add support for Data East, Capcom, Gottlieb, Alvin G., Homepin, Sega and more.
    image: img/story/14-retrocity.webp
  - date: May 2026
    title: REV 3 - All in one
    text: The all-in-one prototype, REV 3, puts everything on one board. It also gets four 3-pin headers for speaker lights. Years ago, Markus and Jan talked about Serum colorizations also sending out LED strip data. After several tests pushing the RP2354B to its limits, that turns out to easily be possible.
    image: img/story/15-all-in-one.webp
  - date: Today
    title: A fresh DMD
    text: With the switch to the outstanding RP2354B, there is no other colour display quite like PPUC/DMD. It was designed specifically for Serum colorizations, keeping the full colour depth of the colour files while remaining a super low latency device.
    image: assets/img/hero/ppucdmd.webp
    fit: contain
    closing: Thank you for reading!
---
PPUC/DMD is a full-colour replacement dot matrix display for real pinball machines. Even without
colorizations it works as a plain LED display on a wide range of DMD systems: WPC, Data East, Sega, Stern
Whitestar, SAM and SPIKE 1, Capcom, Gottlieb/Premier, Alvin G., Homepin and more. The display also works in a
virtual pinball environment over USB, leveraging ZeDMD.

PPUC/DMD uses libraries maintained by [PPUC](https://ppuc.org), the open-source Pinball Power-Up
Controller project.
