---
name: photo-to-character
description: Turn one photo of a person into a small Pixar-style 3D cartoon character (GLB) with photo2character, and put it on a web page where it walks around, clicks things, waves, flips and talks Turkish or English with lip sync. Use when the user wants a cartoon character, mascot, chibi or page companion made from a photo, or wants to change or script one. For a realistic talking avatar use photo2avatar.
argument-hint: "[photo path]"
---

# Photo to a cartoon character

The tool measures the photo and models a character in Blender. It is good at colours and proportions. You are better at
seeing what a hair style, a garment or an accessory is, so your part is to look and correct.

## Steps

1. **First use**: `check_setup`, and pass on what it says is missing. Installing system software is up to the user.
2. **Look at the photo** yourself, then call `read_photo` and compare. Check these, most visible first:
   - `hair.length`, `hair.texture`, `hair.tied` (ponytail, pigtails, braids, bun are never read, only you can see them), `hair.bangs`
   - `headwear.kind` (a bow or headband is never read), `glasses.kind` (round or square)
   - `top.kind`, `top.pattern`, `top.sleeves`; for something open over something else, `jacket` or `blazer` with the
     inner colour as `top.accent`; `dress` hides `bottom`
   - `bottom.kind`, `shoes.kind`; if the notes say they are not in the photo, choose what suits the rest
   - `beard`, and `face.lashes`, which the tool only guesses from the hair
   Leave measured colours alone unless coloured light has clearly changed them.
3. **Build**: `build_character(out_dir, photo=..., changes=["hair.tied=braids", ...])`. About 20 seconds.
4. **Look at `preview.png`** beside the photo. If something a friend would notice is off, change it and build again from
   `recipe.json`. Two or three rounds are plenty: it is a cartoon with a fixed set of parts. Say what it cannot show.
5. **Hand over** the paths.

`list_settings` shows every setting. Without the tools, the same works in a terminal: `photo2character read`, `build --set`.

## On a web page

`copy_player` puts three files into the project. They need three.js r160 or newer as `three` and `three/addons/`: from the
bundler, or with an import map:

```html
<script type="importmap">{"imports": {
  "three": "https://cdn.jsdelivr.net/npm/three@0.186.0/build/three.module.js",
  "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.186.0/examples/jsm/"}}</script>
<script type="module">
import { Companion } from "./player/companion.js";
const c = await Companion.create("character.glb", { size: 220 });
await c.guide([
  { play: "Wave" },
  { say: "Merhaba, ben Ayla!", lang: "tr" },
  { click: "#projects" },                         // walks there, touches it, really clicks it
  { go: "#about", say: "Here is my story.", lang: "en" },
]);
c.roam();                                         // strolls about when nothing else goes on
</script>
```

- Motions: Idle Walk Run Dance Talk Clap (loops), Wave Ok ThumbsUp Nod Shake Tap Point Bow Think Jump Flip Turn Cheer.
- Moods: neutral happy laugh wink calm think sad angry surprised.
- `say` uses the visitor's browser voice, or `audio` (an AudioBuffer of the same text). Browsers allow sound only after the
  visitor has clicked or typed something, so start speech from a click; `mute: true` moves only the lips.
- `Character` in `character.js` is the same without the page: add `c.root` to a three.js scene and call `c.update(seconds)`.
- Never let it click something that buys, sends or deletes.
