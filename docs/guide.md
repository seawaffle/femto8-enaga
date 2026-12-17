# Using femto8 on the SmplTrek

femto8 plays PICO-8 carts on a SmplTrek that runs [Enaga](https://github.com/seawaffle/enaga). This guide covers
installing it, getting carts onto the card and playing them.

femto8 has only been run on the SmplTrek emulator so far, not on a real unit.

- [What you need](#what-you-need)
- [Install femto8](#install-femto8)
- [Add carts](#add-carts)
- [Choose a cart](#choose-a-cart)
- [Play](#play)
- [Saved games](#saved-games)
- [Record the channels separately](#record-the-channels-separately)
- [What differs from PICO-8](#what-differs-from-pico-8)
- [If something goes wrong](#if-something-goes-wrong)
- [Remove femto8](#remove-femto8)

## What you need

- A SmplTrek with **Enaga 1.0.0 or later** ([installing Enaga](https://github.com/seawaffle/enaga#installing)) and
  an SD card in it.
- femto8 itself: `FEMTO8.ENA` from the [latest release](https://github.com/seawaffle/femto8-enaga/releases/latest), unless you
  install it from the browser. You can also [build it](../README.md#build).
- Carts, as `.p8` or `.p8.png` files. femto8 comes with one small cart, `welcome.p8`, and no games.

## Install femto8

Use any of these ways.

### From the browser

On Enaga's [Apps page](https://seawaffle.github.io/enaga/apps/), in Chrome, Edge or Firefox with the unit on USB, choose
**Install** beside femto8. That also puts the welcome cart on the card and starts femto8. The page looks for new apps
every six hours, so a new release takes a while to appear.

### By copying to the card

1. Press **F1 + POWER** for Enaga's menu and choose **USB DRIVE**. The card appears on the computer as a drive. (Or
   take the card out and use a card reader.)
2. Make the folder `/ENAGA/APPS/FEMTO8`, copy `FEMTO8.ENA` into it and rename it to `APP.ENA`.
3. Make a folder `/FEMTO8` at the top of the card and put your carts there. `welcome.p8`, also in the release, is a
   good first one.
4. Eject the drive on the computer. Enaga's menu comes back: choose **femto8** and press **OK**.

### Over USB, with Enaga's tools

With an Enaga checkout or SDK in `../enaga`, `pip install python-rtmidi` done and the unit on USB, run these in this
repository:

```sh
../enaga/enaga unit push carts/welcome.p8 /ENAGA/DATA/FEMTO8/CARTS/welcome.p8
../enaga/enaga install build/FEMTO8/APP.ENA FEMTO8
```

The second command also starts femto8. The paths are those of a build; for the release, give the files you downloaded.

To update femto8, whichever way you use, install the new version over the old one: carts and saved games stay. The
Apps page says when there is a newer femto8 than the one on the card, and its **Install** button becomes **Update**.

## Add carts

femto8 looks for carts in two folders:

| Folder on the card | How to put carts there |
|---|---|
| `/FEMTO8` | USB DRIVE or a card reader |
| `/ENAGA/DATA/FEMTO8/CARTS` | The same ways, or over USB with `enaga unit push` |

Use `/FEMTO8` unless you want to send carts with `enaga unit push`, or have a cart that saves changes to itself (see
[Saved games](#saved-games)). Both folders can have folders of their own.

`enaga unit push` stops the app that is running, so start femto8 again from Enaga's menu afterwards:

```sh
../enaga/enaga unit push my-cart.p8 /ENAGA/DATA/FEMTO8/CARTS/my-cart.p8
```

Many carts are shared on the [PICO-8 forum](https://www.lexaloffle.com/bbs/?cat=7) as `.p8.png` files. These are
pictures with the program inside, so save the original file: a screenshot or a converted copy won't load.

## Choose a cart

<img src="browser.png" width="256" alt="The cart browser: the folder /FEMTO8 with welcome.p8 in it">

femto8 opens with the cart browser.

- **UP** and **DOWN** move, and **OK** opens the cart or folder. `..` is the folder above.
- **CLR** opens a menu with femto8's version and a list of the controls.

It starts in `/FEMTO8`, or in the `CARTS` folder if the card has no `/FEMTO8`. When both have carts, each folder
also lists the other.

## Play

<img src="screen.png" width="256" alt="The welcome cart, showing the buttons, the four sound channels and the keys">

| SmplTrek | In a cart |
|---|---|
| **UP**, **DOWN**, **LEFT**, **RIGHT** | The arrows |
| **OK**, **F7** or any pad in the lower row | 🅾️ (O) |
| **CLR**, **F8** or any pad in the upper row | ❎ (X) |
| **F5** | Pause menu |
| **F1 + POWER** | Enaga's menu |

<img src="pause.png" width="256" alt="The pause menu over the welcome cart: continue, restart, show version, controls, quit">

In the pause menu, **UP** and **DOWN** move and **OK** chooses:

- **continue** goes back to the cart.
- The cart's own entries come next, if it has any. **LEFT** and **RIGHT** can change some of them.
- **restart** starts the cart again.
- **show version** and **controls** show femto8's version and the keys.
- **quit** goes back to the cart browser.

The volume and the screen's brightness are in Enaga's menu, under **SETTINGS**. To switch the unit off, hold
**POWER** for a second.

## Saved games

Carts that keep high scores or progress with `cartdata` work without any setup. The data is in
`/ENAGA/DATA/FEMTO8/CDATA`, one file for each name a cart uses: copy that folder to back it up.

A few carts write to their own file or to another cart (`cstore`). Enaga lets an app write only in its own folder, so:

- A cart can save into itself only from `/ENAGA/DATA/FEMTO8/CARTS`, and only as a `.p8` file.
- A cart saved under another name always goes to `/ENAGA/DATA/FEMTO8/CARTS`.

## Record the channels separately

Connected to a computer by USB, the unit is also an audio interface. Any program can record the stereo mix, **Main**.
With Enaga's **USB SPEED** setting at **HIGH** (the default), a program that can open an 18-channel input can record
**Multitrack**, which has each part on its own stereo pair:

| Multitrack output | What it carries |
|---|---|
| Main | Everything |
| Outs 1 to 4 | The cart's sound channels 0 to 3 |
| Out 5 | Sound the cart makes sample by sample (PCM) |
| Outs 6 to 8 | Nothing |

Together, Outs 1 to 5 add up to exactly what is on Main.

## What differs from PICO-8

- **Colours are greys.** The 16 colours become 16 greys by brightness, and some pairs look the same, such as red and
  dark grey.
- **Sound is simpler.** Looping sound effects, the phaser waveform, sound filters and music fades are missing, and
  high notes are a little out of tune.
- **One player, with buttons only.** There is no second player, mouse or keyboard.
- **No editor or command line.** femto8 only plays carts.
- **Some carts don't run.** femto8 is a separate program from PICO-8 and doesn't do everything PICO-8 does.

## If something goes wrong

| What you see | What to do |
|---|---|
| `FEMTO8 NEEDS NEWER ENAGA` in Enaga's menu (`APP ENTRY FAILED` on Enaga 0.6.0) | femto8 needs Enaga 1.0.0 or later: [update Enaga](https://github.com/seawaffle/enaga#installing). |
| `FEMTO8 NEEDS AN UPDATE` in Enaga's menu (`APP ABI MISMATCH` on Enaga 0.6.0) | femto8 is older than your Enaga. Install its [latest release](https://github.com/seawaffle/femto8-enaga/releases/latest). |
| femto8 isn't in Enaga's menu | Check that the file is exactly `/ENAGA/APPS/FEMTO8/APP.ENA`. |
| The cart browser shows no carts | Check that they are in one of the [two folders](#add-carts). |
| "could not load" | The file isn't a cart, or is damaged. Download the original `.p8` or `.p8.png` again. |
| An error message from the cart | The cart uses something femto8 doesn't do, or has a mistake of its own. |
| The cart is silent | Check **VOLUME** in Enaga's **SETTINGS**. |
| A computer records only stereo | Set **USB SPEED** to **HIGH** in Enaga's **SETTINGS**, and choose the Multitrack device. |
| `enaga unit push` or `enaga install` says there is no card | Close **USB DRIVE** first, by ejecting the drive on the computer. |

Enaga's **STATUS** page, in its menu, shows the last lines of the log. femto8 writes the cart it is loading there,
and so do carts that use `printh`.

## Remove femto8

Delete `/ENAGA/APPS/FEMTO8`. Your carts in `/FEMTO8` stay. `/ENAGA/DATA/FEMTO8` has saved games and any carts you
sent over USB: delete it only if you want those gone too.

femto8 is free software under the MIT licence. PICO-8 is made by [Lexaloffle Games](https://www.lexaloffle.com), who
did not make or endorse this app.
