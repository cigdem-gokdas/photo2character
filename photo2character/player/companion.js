// A character that lives on a web page: it stands over the content, walks to things, clicks them and talks in a bubble.
// The page stays usable, only the character itself takes clicks.
//
//   import { Companion } from "./player/companion.js";
//   const c = await Companion.create("character.glb", { size: 220 });
//   await c.say("Hi! Let me show you around.", { lang: "en" });
//   await c.click("#projects");                          // walks there, touches it, then really clicks it
//   await c.guide([{ go: "#about", say: "This is me." }, { click: "#contact" }, { play: "Flip" }]);
//   c.roam();                                            // left alone, it strolls about and does things
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { Character } from "./character.js";

const PITCH = 0.1;                                            // radians the page looks down on the character
const REACH = 0.21;                                           // metres from its middle to what it touches
const GREETINGS = ["Wave", "Jump", "ThumbsUp", "Ok", "Turn", "Flip", "Cheer"];
const PASTIMES = ["Wave", "Think", "Jump", "Turn", "Dance", "Nod"];
const any = list => list[Math.floor(Math.random() * list.length)];
const wait = ms => new Promise(r => setTimeout(r, ms));

/** Light and tone for a character; used here and in the editor. */
export function light(renderer, scene) {
  renderer.toneMapping = THREE.NeutralToneMapping;
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.6;
  pmrem.dispose();
  const key = new THREE.DirectionalLight(0xffffff, 2);
  key.position.set(1, 1.6, 2.4);
  scene.add(key);
}

const STYLE = `
.p2c { position: fixed; left: 0; top: 0; z-index: 2147483000; pointer-events: none; will-change: transform; }
.p2c canvas { display: block; }
.p2c button { position: absolute; padding: 0; border: 0; background: none; pointer-events: auto; cursor: pointer; border-radius: 40%; }
.p2c button:focus-visible { outline: 2px solid currentColor; }
.p2c p { position: absolute; margin: 0; width: max-content; max-width: 240px; padding: .6em .9em; border-radius: 1em;
  background: #fff; color: #1b1b1f; font: 15px/1.4 system-ui, sans-serif; box-shadow: 0 4px 18px #0003; opacity: 0;
  transition: opacity .2s; }
.p2c p.on { opacity: 1; }
.p2c-ring { position: fixed; z-index: 2147483000; width: 44px; height: 44px; margin: -22px; border-radius: 50%;
  border: 3px solid currentColor; pointer-events: none; animation: p2c-ring .5s ease-out forwards; }
@keyframes p2c-ring { from { transform: scale(.2); opacity: .9 } to { transform: scale(1); opacity: 0 } }`;

export class Companion {
  /** size: the character's height in pixels; x: where it stands, 0..1 of the page's width; onpoke: what a click on it
   *  does; label: its name for screen readers. */
  static async create(url, options = {}) {
    return new Companion(await Character.load(url), options);
  }

  constructor(character, { size = 220, x = 0.85, host = document.body, onpoke = null, label = "Character" } = {}) {
    Object.assign(this, { character, size, onpoke });
    this.scale = size / character.height;                     // pixels in a metre
    this.calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!document.getElementById("p2c-style")) {
      document.head.append(Object.assign(document.createElement("style"), { id: "p2c-style", textContent: STYLE }));
    }
    this.element = Object.assign(document.createElement("div"), { className: "p2c" });
    this.bubble = document.createElement("p");
    this.bubble.setAttribute("role", "status");
    const body = Object.assign(document.createElement("button"), { type: "button", ariaLabel: label });
    body.onclick = () => this.poke();

    this.wide = size * 1.7;                                   // room for arms, jumps and flips
    this.tall = size * 1.8;
    this.foot = size * 0.12;
    const renderer = this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.setSize(this.wide, this.tall);
    this.element.append(renderer.domElement, body, this.bubble);
    Object.assign(body.style, { left: `${this.wide / 2 - size * 0.25}px`, top: `${this.tall - this.foot - size}px`,
      width: `${size * 0.5}px`, height: `${size}px` });
    host.append(this.element);

    this.scene = new THREE.Scene();
    light(renderer, this.scene);
    this.scene.add(character.root, this.shadow());
    const w = this.wide / 2 / this.scale;
    this.camera = new THREE.OrthographicCamera(-w, w, (this.tall - this.foot) / this.scale, -this.foot / this.scale, -5, 5);
    this.camera.rotation.x = -PITCH;

    this.put(innerWidth * x, innerHeight - 8);
    this.abort = new AbortController();
    const on = (type, f) => addEventListener(type, f, { signal: this.abort.signal, passive: true });
    on("pointermove", e => { this.pointer = [e.clientX, e.clientY]; });
    on("resize", () => this.put(...this.inside(this.x, this.y)));
    let last = performance.now();
    renderer.setAnimationLoop(now => { this.tick(Math.min(0.05, (now - last) / 1000)); last = now; });
  }

  shadow() {
    const c = document.createElement("canvas");
    c.width = c.height = 64;
    const g = c.getContext("2d"), shade = g.createRadialGradient(32, 32, 2, 32, 32, 32);
    shade.addColorStop(0, "rgba(0,0,0,.4)");
    shade.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = shade;
    g.fillRect(0, 0, 64, 64);
    const map = new THREE.CanvasTexture(c);
    this.spot = new THREE.Mesh(new THREE.PlaneGeometry(0.42, 0.06), new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false }));
    return this.spot;
  }

  // The character's floor is the page: a metre to its left or towards us is `scale` pixels to the right or down.
  get x() { return this.character.root.position.x * this.scale; }
  get y() { return this.character.root.position.z * this.scale; }

  put(x, y) {
    this.character.root.position.set(x / this.scale, 0, y / this.scale);
  }

  /** The nearest place where the whole character is on the screen. */
  inside(x, y) {
    const side = this.size * 0.3, clamp = (v, a, b) => Math.max(a, Math.min(b, v));
    return [clamp(x, side, Math.max(side, innerWidth - side)), clamp(y, Math.min(this.size, innerHeight - 8), innerHeight - 8)];
  }

  /** The point of the character's world that is seen at a place of the page, `depth` metres before its middle. */
  world(px, py, depth) {
    const z = this.character.root.position.z;
    const up = (this.y - py) / this.scale;
    return new THREE.Vector3(px / this.scale, (up + depth * Math.sin(PITCH)) / Math.cos(PITCH), z + depth);
  }

  tick(dt) {
    const c = this.character, p = c.root.position;
    c.focus = this.target ?? (this.pointer ? this.world(...this.pointer, 0.9) : null);
    c.update(dt);
    this.camera.position.set(p.x, 0, p.z);
    this.spot.position.set(p.x, 0, p.z);
    this.spot.quaternion.copy(this.camera.quaternion);
    this.element.style.transform = `translate(${this.x - this.wide / 2}px, ${this.y - this.tall + this.foot}px)`;
    this.renderer.render(this.scene, this.camera);
  }

  /** Walk to a place of the page: { x, y } in pixels of the window, or an element to stand beside. Far away, it runs. */
  async go(place, { face = 0 } = {}) {
    if (typeof place === "string" || place instanceof Element) {
      const { x, y } = this.beside(await this.show(place));
      place = { x, y };
    }
    const [x, y] = this.inside(place.x ?? this.x, place.y ?? this.y);
    if (this.calm) { this.put(x, y); return true; }
    const far = Math.hypot(x - this.x, y - this.y) / this.scale, run = far > 1;
    const speed = this.character.clips[run ? "Run" : "Walk"].speed;
    return this.character.walkTo(x / this.scale, y / this.scale, { face, run, pace: Math.max(1.2, Math.min(3, far / speed / 2.2)) });
  }

  /** Find an element and bring it into the window. */
  async show(target) {
    const el = typeof target === "string" ? document.querySelector(target) : target;
    if (!el) throw new Error(`photo2character: nothing on the page fits ${target}`);
    const r = el.getBoundingClientRect();
    if (r.top < 0 || r.bottom > innerHeight) {
      el.scrollIntoView({ block: r.height > innerHeight ? "start" : "center", behavior: this.calm ? "auto" : "smooth" });
      for (let last = NaN, now, still = 0; still < 4; last = now) {       // until the page has come to rest
        await wait(50);
        now = el.getBoundingClientRect().top;
        still = now === last ? still + 1 : 0;
      }
    }
    return el;
  }

  /** Where to stand to touch an element, and the point to touch: near its left or right edge, or low in its middle. */
  beside(el) {
    const r = el.getBoundingClientRect(), reach = REACH * this.scale, room = this.size * 0.3;
    const side = r.left - reach > room ? 1 : r.right + reach < innerWidth - room ? -1 : 0;
    const inset = Math.min(16, r.width / 3);
    const at = [side > 0 ? r.left + inset : side < 0 ? r.right - inset : (r.left + r.right) / 2,
      Math.min((r.top + r.bottom) / 2, innerHeight - 20)];
    const [x, y] = this.inside(at[0] - (side || 0.6) * reach, at[1] + this.size * 0.5);
    return { x, y, side, at };
  }

  /** Walk to an element, touch it and click it. */
  async click(target) {
    const el = await this.show(target), { x, y, side, at } = this.beside(el);
    if (!await this.go({ x, y }, { face: side * 1.05 })) return false;
    this.target = this.world(...at, 0.25);
    const touched = this.calm || await this.character.tap(this.world(...at, 0.12));
    if (touched) {
      const ring = Object.assign(document.createElement("i"), { className: "p2c-ring" });
      Object.assign(ring.style, { left: `${at[0]}px`, top: `${at[1]}px`, color: getComputedStyle(el).color });
      document.body.append(ring);
      ring.onanimationend = () => ring.remove();
      el.click();
      await wait(450);
    }
    this.target = null;
    this.character.walkTo(x / this.scale, y / this.scale, { face: 0 });
    return touched;
  }

  /** Speak, with the words in a bubble. The options are those of Character.say; `bubble: false` leaves it away. */
  async say(text, options = {}) {
    if (options.bubble !== false) {
      this.bubble.textContent = text;
      const right = this.x > innerWidth / 2;                  // the bubble hangs towards the middle of the page
      Object.assign(this.bubble.style, { bottom: `${this.foot + this.size * 0.93}px`, left: right ? "auto" : "55%", right: right ? "55%" : "auto" });
      this.bubble.classList.add("on");
    }
    await this.character.say(text, options);
    if (this.bubble.textContent === text) this.bubble.classList.remove("on");
  }

  play(name, options) { return this.character.play(name, options); }
  mood(name) { return this.character.mood(name); }

  /** What happens when somebody clicks the character. */
  poke() {
    if (this.onpoke) this.onpoke(this); else this.play(any(GREETINGS));
  }

  /** A tour: steps one after the other, each with any of go, click, say (and lang), play, mood, wait (seconds). */
  async guide(steps) {
    this.busy = true;
    try {
      for (const s of steps) {
        if (s.mood) this.mood(s.mood);
        if (s.go) await this.go(s.go);
        if (s.click) await this.click(s.click);
        if (s.play) await this.play(s.play, s);
        if (s.say) await this.say(s.say, s);
        if (s.wait) await wait(s.wait * 1000);
      }
    } finally { this.busy = false; }
  }

  /** Every few seconds a stroll or a small act, while nothing else is going on. roam(false) ends it. */
  roam(on = true) {
    clearTimeout(this.next);
    if (!on || this.calm) return;
    this.next = setTimeout(async () => {
      const c = this.character;
      if (!this.busy && !c.job && !c.trip && !document.hidden) {
        if (Math.random() < 0.5) await this.go({ x: Math.random() * innerWidth, y: innerHeight - 8 });
        else await this.play(any(PASTIMES), { seconds: 3 });
      }
      if (!this.gone) this.roam();
    }, 4000 + 6000 * Math.random());
  }

  dispose() {
    this.gone = true;
    clearTimeout(this.next);
    this.abort.abort();
    this.character.stop();
    this.renderer.setAnimationLoop(null);
    this.renderer.dispose();
    this.element.remove();
  }
}
