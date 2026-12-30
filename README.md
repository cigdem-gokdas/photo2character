<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="art/hero-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="art/hero-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="art/hero-dark.svg">
  <img src="art/hero-light.svg" width="860" alt="photo2character. One photo in, a little cartoon you out, who walks over your web page, clicks and talks. 19 motions, lip sync in Turkish and English. A girl with braids made of dots raises her arm and waves.">
</picture>

# photo2character

[Türkçe](README.tr.md)

For portfolios and other pages that want a host. photo2character reads hair, skin, glasses, beard and clothes from a photo, models a big-headed cartoon character in Blender and gives you a GLB with a skeleton, a talking face and motions. A small player puts it on your page. It needs no graphics card and no paid service.

<img src="docs/page.webp" width="860" alt="A recording: the character waves on a portfolio page, runs to the Work button, presses it with her finger, the section opens, she explains it in a speech bubble and goes on to the next button">

This is [examples/page](examples/page/index.html), recorded. She walks to a button, touches it, and the button is really clicked.

<img src="docs/people.webp" width="860" alt="Six pairs: a photo on the left and the character built from it on the right, with the same hair, skin and clothes colours">

What the tool made of six photos on its own. The people are computer-made. It takes a simple view of clothes: the dungarees became a T-shirt and jeans, the blue shirt a sweater. The shirt takes one setting to correct (`top.kind=shirt`), by you or by Claude; dungarees are not among the clothes yet.

<img src="docs/styles.webp" width="860" alt="Six characters: a dotted dress, braids with a yellow jacket, curls with glasses and a hoodie, a headscarf with a striped sweater, a red cap with a plaid shirt, a beard with a blazer">

What the settings can do: hair, headwear, glasses, beards, clothes, patterns.

## Run it

You need Linux or WSL, [Blender](https://www.blender.org/download/) 4.2 or newer and [uv](https://docs.astral.sh/uv/). If Blender is not on your PATH, set `BLENDER` to its program file. The first photo downloads 51 MB of models.

```bash
git clone https://github.com/cigdem-gokdas/photo2character && cd photo2character
uv sync
uv run photo2character doctor                    # says what is missing
uv run photo2character build examples/ayla.jpg
```

After about 20 seconds (Ryzen 5 7500F) `out/ayla` holds:

| File | |
|---|---|
| `character.glb` | the character for the web, about 6 MB, plain glTF 2.0 |
| `character.blend` | the same for Blender |
| `preview.png` | a picture of it |
| `recipe.json` | what the photo was read as; edit it and build again |

Correct what was misread, or start from a recipe instead of a photo:

```bash
uv run photo2character build examples/ayla.jpg --set hair.tied=braids --set top.kind=jacket
uv run photo2character settings                  # every setting and its values
```

Prefer a page with buttons? `uv run photo2character web` opens one in Turkish or English: drop a photo, change the settings, build, try the motions and let it talk. The photo stays on your computer.

## Put it on your page

```bash
uv run photo2character player my-site/player     # copies three small JavaScript files
```

Copy `character.glb` next to your page, then:

```html
<script type="importmap">{"imports": {
  "three": "https://cdn.jsdelivr.net/npm/three@0.186.0/build/three.module.js",
  "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.186.0/examples/jsm/"}}</script>
<script type="module">
import { Companion } from "./player/companion.js";

const c = await Companion.create("character.glb", { size: 220 });
await c.play("Wave");
await c.click("#projects");                      // walks there, touches it, clicks it
await c.say("These are my projects.", { lang: "en" });
await c.say("Bunlar da projelerim.", { lang: "tr" });
c.roam();                                        // strolls about by itself
</script>
```

| Call | What it does |
|---|---|
| `go(place)` | walk or run to an element or `{x, y}` |
| `click(element)` | go there, touch it and click it |
| `say(text, {lang, audio, mute, bubble})` | talk with moving lips: the visitor's browser voice, your recording, or silently |
| `play(motion)` | see the list below |
| `mood(name)` | neutral, happy, laugh, wink, calm, think, sad, angry, surprised |
| `guide(steps)` | a tour: `[{go: "#about", say: "..."}, {click: "#work"}, {play: "Flip"}]` |
| `roam()` | small acts and strolls while nothing else happens |

It looks at the mouse pointer, and does something when clicked (`onpoke` changes what). For visitors who prefer reduced motion it does not walk or roam. Browsers play a voice only after the visitor has clicked or typed. In your own three.js scene use `Character` from `character.js`.

<img src="docs/motions.webp" width="860" alt="Ten poses of one character: wave, OK sign with a wink, thumbs up, clap, think, jump, flip, dance, bow, cheer">

Motions: Idle, Walk, Run, Dance, Talk, Clap, Wave, Ok, ThumbsUp, Nod, Shake, Tap, Point, Bow, Think, Jump, Flip, Turn, Cheer. A new one is a few key poses in [motions.py](photo2character/blender/motions.py). The bones have Mixamo names, the face has the 15 Oculus visemes and the usual ARKit names for lids, brows and smile, so other tools can drive it too.

## With Claude

Claude looks at the photo, corrects the recipe where the tool misread it, compares the result with the photo, and can write the tour for your page. Set `PHOTO2CHARACTER_PROJECT` to the folder you cloned, then:

```text
/plugin marketplace add cigdem-gokdas/photo2character
/plugin install photo2character@photo2character
```

This brings the skill and the MCP server. For another MCP client, start `uv run --script plugin/mcp/server.py`.

## How it works

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="art/flow-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="art/flow-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="art/flow-dark.svg">
  <img src="art/flow-light.svg" width="860" alt="From photo to web page: MediaPipe reads the photo into a recipe that you can edit, Blender models the character, the GLB holds body, face and motions, three.js plays it on a web page">
</picture>

1. **Read.** MediaPipe finds the face, the joints and the areas of hair, skin and cloth. Plain image measurements turn them into a recipe. Coloured light is taken off the skin.
2. **Model.** No ready-made meshes and no generated ones: head, hair locks, clothes and hands are formulas, so lids close, the mouth opens and every finger moves.
3. **Move.** Motions are key poses, solved so that feet stay on the floor and hands meet their target.
4. **Talk.** Text becomes mouth shapes by the spelling rules of Turkish and English, timed to the voice.

| Part | Technology | What it does here |
|---|---|---|
| Reading | MediaPipe, NumPy, Pillow | photo to recipe, on the processor |
| Modelling | Blender, its Python and OpenVDB | recipe to GLB, without a window |
| Player | three.js, JavaScript | walking, touching, gaze, lip sync |
| Page and tools | Python standard library, MCP | local editor, command line, Claude |
| Quality | pytest, Ruff, GitHub Actions | tests on every push |

## Tests

`uv run pytest` runs 36 tests. One builds a whole character and needs Blender; three need Node. Both are skipped where these are missing.

## Limits

- It is a likeness in the way a cartoon is: colours, hair, clothes and accessories, not the exact face.
- One person, face towards the camera. Without legs in the photo, trousers and shoes are made up.
- Ponytails, braids, buns, bows and headbands are never read from a photo. Set them, or let Claude do it.
- Prints on clothes are not copied. The patterns are stripes, pinstripes, plaid and dots.
- Lip sync covers Turkish and English. The voice depends on the visitor's browser; without one, only the lips move.
- The local page and the example load three.js from the internet.

**Want to help?** [CONTRIBUTING.md](CONTRIBUTING.md) lists what nobody has tried yet, and what is missing.

## License

[Apache 2.0](LICENSE). If you redistribute it, keep the [NOTICE](NOTICE) file. The MediaPipe models are downloaded, not included, and are Apache 2.0 too. Ask people before you turn their photo into a character.
