// The page of `photo2character web`: photo -> recipe -> character, and everything the character can do.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { Character, MOODS } from "./player/character.js";
import { Companion, light } from "./player/companion.js";

const $ = id => document.getElementById(id);
const WORDS = {
  en: {
    drop: "Choose or drop a photo of one person", build: "Build the character", motions: "Motions", moods: "Moods", speech: "Speech",
    voice: "Voice", say: "Say it", page: "On a page", tour: "Walk over this page", files: "Files", recipe: "Recipe",
    start: "Start with a photo, or set the character up by hand.", reading: "Reading the photo …",
    ready: "Check the settings, then build.", building: "Blender is at work, about 20 seconds …",
    text: "Hello! I was made from a photo, and I can walk, jump and talk.",
    tour1: "I can walk over your page.", tour2: "And press its buttons!",
  },
  tr: {
    drop: "Tek kişinin göründüğü bir fotoğraf seç ya da bırak", build: "Karakteri oluştur", motions: "Hareketler", moods: "Yüz ifadeleri",
    speech: "Konuşma", voice: "Ses", say: "Söyle", page: "Sayfada", tour: "Bu sayfada gez", files: "Dosyalar", recipe: "Tarif",
    start: "Bir fotoğrafla başla ya da karakteri elle ayarla.", reading: "Fotoğraf okunuyor …",
    ready: "Ayarlara bak, sonra oluştur.", building: "Blender çalışıyor, yaklaşık 20 saniye …",
    text: "Merhaba! Ben bir fotoğraftan yapıldım; yürüyebilir, zıplayabilir ve konuşabilirim.",
    tour1: "Sayfanda gezebilirim.", tour2: "Düğmelerine de basabilirim!",
    // settings and their values
    name: "ad", skin: "ten", eyes: "gözler", lips: "dudaklar", hair: "saç", beard: "sakal", glasses: "gözlük", headwear: "başlık",
    top: "üst", bottom: "alt", shoes: "ayakkabı", face: "yüz", build_: "yapı", color: "renk", length: "uzunluk", texture: "doku",
    tied: "toplama", bangs: "kâkül", kind: "tür", accent: "ikinci renk", pattern: "desen", sleeves: "kollar", width: "genişlik",
    jaw: "çene", brows: "kaşlar", nose: "burun", lashes: "kirpikler",
    none: "yok", bald: "kel", buzz: "üç numara", short: "kısa", medium: "orta", long: "uzun", straight: "düz", wavy: "dalgalı",
    curly: "kıvırcık", ponytail: "at kuyruğu", pigtails: "iki kuyruk", braids: "örgü", bun: "topuz", full: "tam", side: "yana",
    curtain: "ortadan ayrık", stubble: "kirli", mustache: "bıyık", goatee: "keçi sakalı", round: "yuvarlak", square: "köşeli",
    sunglasses: "güneş gözlüğü", bow: "fiyonk", headband: "taç", cap: "şapka", beanie: "bere", headscarf: "başörtüsü", tshirt: "tişört",
    shirt: "gömlek", sweater: "kazak", hoodie: "kapüşonlu", jacket: "ceket", blazer: "blazer", dress: "elbise", plain: "düz",
    stripes: "çizgili", pinstripes: "ince çizgili", plaid: "ekose", dots: "puantiyeli", trousers: "pantolon", jeans: "kot", shorts: "şort",
    skirt: "etek", sneakers: "spor", boots: "bot", flats: "babet",
    neutral: "sakin", happy: "mutlu", laugh: "gülen", wink: "göz kırpan", calm: "huzurlu", think: "düşünen", sad: "üzgün",
    angry: "kızgın", surprised: "şaşkın",
    Idle: "dur", Walk: "yürü", Run: "koş", Dance: "dans et", Talk: "anlat", Clap: "alkışla", Wave: "el salla", Ok: "tamam işareti",
    ThumbsUp: "beğen", Nod: "başını salla", Shake: "hayır de", Tap: "tıkla", Point: "göster", Bow: "eğil", Think: "düşün",
    Jump: "zıpla", Flip: "takla at", Turn: "dön", Cheer: "sevin",
  },
};
let lang = navigator.language.startsWith("tr") ? "tr" : "en";
const t = key => WORDS[lang][key] ?? WORDS.en[key] ?? key.replace("_", "");
const get = (tree, path) => path.split(".").reduce((o, k) => o[k], tree);
let status = "start", character = null, companion = null, built = null;

const { choices, default: recipe } = await (await fetch("settings.json")).json();

function tell(key) {
  status = key;
  $("status").textContent = t(key);
}

async function post(path, body) {
  const answer = await (await fetch(path, { method: "POST", body })).json();
  if (answer.error) throw new Error(answer.error);
  return answer;
}

/** Run a step that takes a while: nothing else can be started, and what goes wrong is shown. */
async function during(key, step) {
  tell(key);
  $("build").disabled = $("photo").disabled = true;
  try { await step(); } catch (error) { tell(error.message); }
  $("build").disabled = $("photo").disabled = false;
}

// --- the recipe as a form -----------------------------------------------------------------------------------------------
function field(path, key) {
  const value = get(recipe, path), label = document.createElement("label");
  let input;
  if (choices[path]) {
    input = document.createElement("select");
    input.append(...choices[path].map(c => new Option(t(c), c)));
  } else {
    input = document.createElement("input");
    if (typeof value === "number") Object.assign(input, { type: "range", min: 0, max: 1, step: 0.01 });
    else input.type = path === "name" ? "text" : "color";
  }
  input.value = value;
  input.oninput = () => {
    const parents = path.split("."), last = parents.pop();
    parents.reduce((o, k) => o[k], recipe)[last] = input.type === "range" ? +input.value : input.value;
  };
  label.append(t(key), input);
  return label;
}

function draw() {
  document.documentElement.lang = lang;
  for (const e of document.querySelectorAll("[data-t]")) e.textContent = t(e.dataset.t);
  for (const e of document.querySelectorAll("[data-l]")) e.ariaLabel = t(e.dataset.l);
  $("language").textContent = lang === "tr" ? "English" : "Türkçe";
  $("text").value = t("text");
  $("lang").value = lang;
  tell(status);
  $("recipe").replaceChildren(...Object.entries(recipe).map(([key, value]) => {
    if (typeof value !== "object") return field(key, key === "build" ? "build_" : key);
    const group = document.createElement("fieldset"), title = document.createElement("legend");
    title.textContent = t(key);
    group.append(title, ...Object.keys(value).map(k => field(`${key}.${k}`, k)));
    return group;
  }));
  const buttons = (names, act) => names.map(name => {
    const b = Object.assign(document.createElement("button"), { type: "button", textContent: t(name) });
    b.onclick = () => act(name);
    return b;
  });
  $("motions").replaceChildren(...buttons(character?.motions ?? [], name => character.play(name, { seconds: 4 })));
  $("moods").replaceChildren(...buttons(Object.keys(MOODS), name => character.mood(name)));
}

// --- the stage -----------------------------------------------------------------------------------------------------------
const stage = $("stage"), renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true }), scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(20, 1, 0.05, 60), controls = new OrbitControls(camera, renderer.domElement);
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
stage.append(renderer.domElement);
light(renderer, scene);
camera.position.set(0, 0.75, 3.9);
controls.target.set(0, 0.52, 0);
Object.assign(controls, { enableDamping: true, enablePan: false, minDistance: 1.2, maxDistance: 7 });
new ResizeObserver(() => {
  renderer.setSize(stage.clientWidth, stage.clientHeight);
  camera.aspect = stage.clientWidth / stage.clientHeight;
  camera.updateProjectionMatrix();
}).observe(stage);
let last = performance.now();
renderer.setAnimationLoop(now => {
  controls.update();
  if (character) {
    character.focus = camera.position;
    character.update(Math.min(0.05, (now - last) / 1000));
  }
  last = now;
  renderer.render(scene, camera);
});

async function show(folder) {
  const next = await Character.load(`${folder}/character.glb?${Date.now()}`);
  if (character) { character.stop(); scene.remove(character.root); }
  companion?.dispose();
  companion = null;
  character = next;
  scene.add(character.root);
  $("act").inert = false;
  $("glb").href = `${folder}/character.glb`;
  $("blend").href = `${folder}/character.blend`;
  $("json").href = `${folder}/recipe.json`;
  draw();
  character.play("Wave");
}

// --- what the visitor does -----------------------------------------------------------------------------------------------
async function take(file) {
  if (!file) return;
  $("shown").src = URL.createObjectURL(file);
  $("shown").hidden = false;
  await during("reading", async () => {
    const answer = await post("read", file);
    Object.assign(recipe, answer.recipe, { name: file.name.replace(/\.[^.]*$/, "") });
    $("notes").replaceChildren(...answer.notes.map(n => Object.assign(document.createElement("li"), { textContent: n })));
    status = "ready";
    draw();
  });
}
$("photo").onchange = e => take(e.target.files[0]);
$("drop").ondragover = e => { e.preventDefault(); $("drop").classList.add("over"); };
$("drop").ondragleave = () => $("drop").classList.remove("over");
$("drop").ondrop = e => { e.preventDefault(); $("drop").classList.remove("over"); if (!$("photo").disabled) take(e.dataTransfer.files[0]); };
$("recipe").onsubmit = e => e.preventDefault();
$("build").onclick = () => during("building", async () => {
  built = await post("build", JSON.stringify(recipe));
  $("path").textContent = built.path;
  await show(built.folder);
  tell("");
});
$("speech").onsubmit = e => { e.preventDefault(); character.say($("text").value, { lang: $("lang").value }); };
$("language").onclick = () => { lang = lang === "tr" ? "en" : "tr"; draw(); };
$("tour").onclick = async () => {
  if (companion) { companion.dispose(); companion = null; return; }
  const c = companion = await Companion.create($("glb").href, { size: 200, x: 0.5 });
  await c.guide([{ say: t("tour1"), lang }, { say: t("tour2"), lang }, { click: $("language") }, { play: "Flip" }]);
  if (companion === c) c.roam();
};
draw();
