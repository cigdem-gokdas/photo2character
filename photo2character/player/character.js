// photo2character player: brings a character GLB to life in a three.js scene. It breathes, blinks, looks around, plays the
// motions inside the file, walks, touches things and talks. Needs three.js only.
//
//   const c = await Character.load("character.glb");
//   scene.add(c.root);
//   c.update(seconds);                                  // every frame
//   c.play("Wave");  c.mood("happy");  c.say("Merhaba!", { lang: "tr" });
//   await c.walkTo(1, 0.5);  await c.tap(point);
//
// The body moves in layers, each frame from the bottom up: rest pose, Idle, walking, motions fading in and out, then the
// head's and the eyes' own small turns.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { LipTrack, listen, place, split } from "./lips.js";

const FADE = 0.22;                                            // s, motions in and out
const TURN = 7;                                               // rad/s, turning while walking
const RAD = Math.PI / 180;
const HEAD_YAW = 24, HEAD_PITCH = 14, EYE_YAW = 7, EYE_PITCH = 4.5;      // degrees; the eyes are big, so they turn little
const both = (k, v) => ({ [k + "Left"]: v, [k + "Right"]: v });
export const MOODS = {
  neutral: {},
  happy: { ...both("mouthSmile", 0.65), ...both("eyeSquint", 0.15), browInnerUp: 0.2 },
  laugh: { ...both("mouthSmile", 0.9), ...both("eyeSquint", 0.45), jawOpen: 0.4, browInnerUp: 0.3 },
  wink: { ...both("mouthSmile", 0.75), eyeBlinkLeft: 1, browOuterUpRight: 0.5 },
  calm: { ...both("mouthSmile", 0.3), ...both("eyeBlink", 0.75) },
  think: { mouthPucker: 0.35, browDownLeft: 0.35, browOuterUpRight: 0.7 },
  sad: { ...both("mouthFrown", 0.7), browInnerUp: 0.8, ...both("eyeSquint", 0.2) },
  angry: { ...both("browDown", 0.9), ...both("mouthFrown", 0.4), ...both("eyeSquint", 0.3) },
  surprised: { browInnerUp: 0.8, ...both("browOuterUp", 0.7), ...both("eyeWide", 0.8), viseme_O: 0.5 },
};
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const smooth = x => { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); };
const turned = a => Math.atan2(Math.sin(a), Math.cos(a));     // the short way round

/** One motion of the file, sampled by us. */
class Motion {
  constructor(clip, root, about = {}) {
    Object.assign(this, { name: clip.name, duration: clip.duration, loop: false, touch: 0.5 }, about);
    this.tracks = clip.tracks.map(t => {
      const cut = t.name.lastIndexOf(".");
      return { bone: root.getObjectByName(t.name.slice(0, cut)), kind: t.name.slice(cut + 1), curve: t.createInterpolant() };
    });
  }

  apply(time, weight) {
    for (const { bone, kind, curve } of this.tracks) {
      const v = curve.evaluate(time);
      if (kind === "quaternion") bone.quaternion.slerp(Motion.q.fromArray(v).normalize(), weight);
      else bone.position.lerp(Motion.p.fromArray(v), weight);
    }
  }
}
Motion.q = new THREE.Quaternion();
Motion.p = new THREE.Vector3();

export class Character {
  static async load(url, onProgress) {
    return new Character(await new GLTFLoader().loadAsync(url, onProgress));
  }

  constructor(gltf) {
    const body = gltf.scene;
    this.root = new THREE.Group();                            // where the character stands and which way it faces
    this.root.add(body);
    this.bones = {};
    this.rest = [];
    this.meshes = [];
    let about = {};
    body.traverse(o => {
      if (o.isBone) { this.bones[o.name] = o; this.rest.push([o, o.quaternion.clone(), o.position.clone()]); }
      if (o.isMesh) o.frustumCulled = false;                  // a skinned mesh leaves its rest-pose box
      if (o.morphTargetDictionary) this.meshes.push(o);
      if (o.userData.photo2character) about = JSON.parse(o.userData.photo2character).motions;
    });
    this.shapes = new Set(this.meshes.flatMap(m => Object.keys(m.morphTargetDictionary)));
    this.clips = Object.fromEntries(gltf.animations.map(c => [c.name, new Motion(c, body, about[c.name])]));
    this.motions = Object.keys(this.clips);
    this.root.updateMatrixWorld(true);
    this.height = new THREE.Box3().setFromObject(body).max.y;
    this.upright = new Map(["Head", "LeftEye", "RightEye"].map(n =>   // how they are turned at rest
      [n, this.bones[n].getWorldQuaternion(new THREE.Quaternion()).invert()]));
    this.time = 0;
    this.active = [];
    this.face = {};
    this.moodNow = {};
    this.moodName = "neutral";
    this.focus = null;                                        // a point to look at (THREE.Vector3)
    this.stride = { t: 0, weight: 0, pace: 1, clip: this.clips.Walk };
    this.gaze = { head: [0, 0], eyes: [0, 0], aside: [0, 0], next: 0 };
    this.nextBlink = 1.5;
    this.update(0);
  }

  /** Play a motion; it fades in over what is playing. A loop runs until the next motion, stop(), or for `seconds`.
   *  Resolves to true at its end, to false when something else came first or the name is unknown. */
  play(name, { seconds = null } = {}) {
    const motion = this.clips[name];
    if (!motion) return Promise.resolve(false);
    this.settle();
    const end = motion.loop ? seconds ?? Infinity : motion.duration;
    return new Promise(done => { this.active.push({ motion, t: 0, end, leave: null, done }); });
  }

  /** Let the motions that are playing fade out. */
  settle() {
    for (const a of this.active) if (a.leave === null) { a.leave = a.t; a.done?.(false); a.done = null; }
  }

  /** Go to (x, z) on the floor, then turn to `face` (radians, 0 looks along +z; null keeps the heading).
   *  Resolves to true on arrival, to false when stopped or sent elsewhere. */
  walkTo(x, z, { face = 0, run = false, pace = 1 } = {}) {
    this.trip?.done(false);
    return new Promise(done => { this.trip = { x, z, face, run, pace, done }; });
  }

  /** Touch a point (THREE.Vector3) with the right index finger. Resolves to true at the touch. */
  tap(point = null) {
    this.play("Tap");
    const a = this.active[this.active.length - 1];
    a.point = point;
    return new Promise(done => { a.touch = done; });
  }

  /** Stop motions, walking and speech. */
  stop() {
    this.trip?.done(false);
    this.trip = null;
    this.settle();
    this.hush();
  }

  mood(name) {
    if (!(name in MOODS)) return false;
    this.moodName = name;
    return true;
  }

  // --- speech ---------------------------------------------------------------------------------------------------------
  /** Say a text. lang: "tr" | "en". audio: an AudioBuffer of the text being spoken; without it the browser's voice is
   *  used. words: exact timings [[word, start, end], ...] in seconds. mute: lips only. gesture: move the arms along.
   *  Resolves when it is over. */
  say(text, { lang = "en", audio = null, words = null, mute = false, gesture = true } = {}) {
    this.hush();
    const list = words ? words.flatMap(([w, a, b]) => split(w, lang).slice(0, 1).map(x => ({ ...x, start: a, end: b })))
      : split(text, lang);
    if (!list.length) return Promise.resolve();
    let heard = null;
    if (audio && !words) {
      heard = listen(audio.getChannelData(0), audio.sampleRate);
      place(list, audio.duration, heard.spans);
    } else if (!words) place(list);
    const job = this.job = { track: new LipTrack(list, heard?.loud), list, t: 0, running: false, shift: 0 };
    const over = new Promise(r => { job.done = r; });
    if (gesture && this.clips.Talk && !this.active.some(a => a.leave === null)) {
      this.play("Talk");
      job.gesture = this.active[this.active.length - 1];
    }
    if (audio) this.playSound(job, audio);
    else if (mute || !("speechSynthesis" in window)) job.running = true;
    else this.browserVoice(job, text, lang);
    return over;
  }

  /** Stop talking at once; the mouth closes softly. */
  hush() {
    const job = this.job;
    if (!job) return;
    this.job = null;
    if (job.gesture) job.gesture.leave ??= job.gesture.t;
    try { job.source?.stop(); } catch { /* it was over already */ }
    if (job.utterance) speechSynthesis.cancel();
    job.done();
  }

  playSound(job, buffer) {
    const c = this.context ??= new AudioContext();
    c.resume();
    job.source = c.createBufferSource();
    job.source.buffer = buffer;
    job.source.connect(c.destination);
    job.source.start();
    const t0 = c.currentTime;
    job.clock = () => c.currentTime - t0 - (c.outputLatency || 0);          // the lips follow what is heard
    job.running = true;
  }

  async browserVoice(job, text, lang) {
    const synth = speechSynthesis;
    if (!synth.getVoices().length) {                                        // Chrome lists them a moment later
      await new Promise(r => { synth.addEventListener("voiceschanged", r, { once: true }); setTimeout(r, 1500); });
    }
    if (this.job !== job) return;
    const fits = synth.getVoices().filter(v => v.lang.toLowerCase().startsWith(lang));
    const voice = fits.find(v => v.localService) ?? fits[0];
    if (!voice) { job.running = true; return; }                             // lips only
    const u = job.utterance = new SpeechSynthesisUtterance(text);
    u.lang = voice.lang;
    u.voice = voice;
    u.pitch = 1.15;
    const go = () => { job.running = true; };
    u.onstart = u.onerror = go;
    u.onboundary = e => {                                                   // the voice says where it is at each word
      if (e.name && e.name !== "word") return;
      const w = job.list.find(x => x.at + x.text.length > e.charIndex);
      if (w) { job.running = true; job.shift = w.start - job.t; }
    };
    u.onend = () => { job.t = Math.max(job.t, job.track.end); };
    setTimeout(go, 1500);                                                   // some voices never report a start
    synth.speak(u);
  }

  // --- every frame ----------------------------------------------------------------------------------------------------
  update(dt) {
    dt = Math.max(0, dt);                                     // the first frame can be older than the clock
    this.time += dt;
    for (const [bone, q, p] of this.rest) { bone.quaternion.copy(q); bone.position.copy(p); }
    this.clips.Idle.apply(this.time % this.clips.Idle.duration, 1);
    this.travel(dt);
    this.move(dt);
    this.express(dt);
  }

  /** One step of the way. The walk's weight is also its pace, so the feet stay where they are put. */
  travel(dt) {
    const s = this.stride, p = this.root.position, trip = this.trip;
    let want = 0;
    if (trip) {
      s.clip = trip.run ? this.clips.Run : this.clips.Walk;
      s.pace = trip.pace;
      const dx = trip.x - p.x, dz = trip.z - p.z, far = Math.hypot(dx, dz);
      let turn;
      if (far > 0.004 && !trip.there) {
        turn = turned(Math.atan2(dx, dz) - this.root.rotation.y);
        want = clamp(far / (0.25 * s.clip.speed * s.pace), 0.25, 1);
        const step = Math.min(far, s.clip.speed * s.pace * smooth(s.weight) * dt * Math.max(0, Math.cos(turn)));
        p.x += dx / far * step;
        p.z += dz / far * step;
      } else {
        trip.there = true;
        turn = trip.face === null ? 0 : turned(trip.face - this.root.rotation.y);
        want = Math.abs(turn) > 0.25 ? 0.4 : 0;               // small steps while turning on the spot
        if (Math.abs(turn) < 0.02) { this.trip = null; trip.done(true); }
      }
      this.root.rotation.y += clamp(turn * 10 * dt, -TURN * dt, TURN * dt);
    }
    s.weight += clamp(want - s.weight, -dt / 0.2, dt / 0.2);
    if (s.weight > 0) {
      s.t = (s.t + dt * s.pace) % s.clip.duration;
      s.clip.apply(s.t, smooth(s.weight));
    }
  }

  move(dt) {
    for (const a of [...this.active]) {
      a.t += dt;
      const { motion } = a, out = a.leave === null ? (a.end - a.t) / FADE : 1 - (a.t - a.leave) / FADE;
      a.weight = smooth(a.t / FADE) * smooth(out);
      motion.apply(motion.loop ? a.t % motion.duration : Math.min(a.t, motion.duration), a.weight);
      const hit = motion.touch * motion.duration;
      if (a.point) this.reach(a.point, a.weight * smooth((a.t - 0.1) / (hit - 0.12)) * smooth((motion.duration - a.t) / 0.4));
      if (a.touch && (a.leave !== null || a.t >= hit)) { a.touch(a.leave === null); a.touch = null; }
      if (a.t >= a.end) { a.done?.(a.leave === null); a.done = null; }
    }
    this.active = this.active.filter(a => a.t < a.end && (a.leave === null || a.t - a.leave < FADE));
  }

  /** Turn the right arm so that its index finger points at a place. */
  reach(at, weight) {
    const arm = this.bones.RightArm;
    this.root.updateMatrixWorld(true);
    const from = arm.getWorldPosition(new THREE.Vector3());
    const now = this.bones.RightHandIndex3.getWorldPosition(new THREE.Vector3()).sub(from).normalize();
    const q = new THREE.Quaternion().setFromUnitVectors(now, at.clone().sub(from).normalize());
    this.turnBone(arm, new THREE.Quaternion().slerp(q, weight));
  }

  /** Turn a bone by a rotation given in world directions. */
  turnBone(bone, q) {
    const parent = bone.parent.getWorldQuaternion(new THREE.Quaternion());
    bone.quaternion.premultiply(parent.clone().invert().multiply(q).multiply(parent));
    bone.updateWorldMatrix(false, true);
  }

  express(dt) {
    const want = {}, add = (k, v) => { want[k] = (want[k] ?? 0) + v; };
    const talking = this.job?.running, moods = {};
    for (const [k, v] of Object.entries(MOODS[this.moodName])) moods[k] = v;
    for (const a of this.active) {                            // some motions bring their own face
      for (const [k, v] of Object.entries(MOODS[a.motion.mood] ?? {})) moods[k] = Math.max(moods[k] ?? 0, v * a.weight);
    }
    for (const k of new Set([...Object.keys(moods), ...Object.keys(this.moodNow)])) {
      const old = this.moodNow[k] ?? 0, v = this.moodNow[k] = old + ((moods[k] ?? 0) - old) * (1 - Math.exp(-dt * 8));
      add(k, talking && /^(mouth|jaw|viseme)/.test(k) ? v * 0.4 : v);
    }
    let nod = 0;
    if (talking) {
      const job = this.job;
      if (job.clock) job.t = job.clock();
      else {
        const s = clamp(job.shift, -0.6 * dt, 2 * dt);        // catch up with the voice, no jumps
        job.t += dt + s;
        job.shift -= s;
      }
      for (const [k, v] of Object.entries(job.track.at(job.t))) add(k, v);
      nod = 2.5 * Math.sin(job.t * 5.1) * Math.sin(job.t * 1.3);
      if (job.t > job.track.end) this.hush();
    }
    this.look(dt, nod);
    this.blink(add);
    for (const k of this.shapes) {
      const v = clamp(want[k] ?? 0, 0, 1), old = this.face[k] ?? 0;
      this.face[k] = k.startsWith("eyeBlink") ? v : old + (v - old) * (1 - Math.exp(-dt * (k.startsWith("viseme") ? 38 : 22)));
    }
    for (const m of this.meshes) {
      for (const k in m.morphTargetDictionary) m.morphTargetInfluences[m.morphTargetDictionary[k]] = this.face[k];
    }
  }

  blink(add) {
    if (this.time >= this.nextBlink) {
      this.blinkAt = this.time;
      this.nextBlink = this.time + (Math.random() < 0.15 ? 0.35 : 2 + 3.5 * Math.random());
    }
    const t = this.time - (this.blinkAt ?? -9);
    const lid = t < 0.07 ? smooth(t / 0.07) : t < 0.11 ? 1 : 1 - smooth((t - 0.11) / 0.14);
    add("eyeBlinkLeft", lid);
    add("eyeBlinkRight", lid);
  }

  /** The eyes go to the focus first, the head follows part of the way. */
  look(dt, nod) {
    const { Head: head, Neck: neck, LeftEye: l, RightEye: r } = this.bones, g = this.gaze;
    this.root.updateMatrixWorld(true);
    const turn = head.getWorldQuaternion(new THREE.Quaternion()).multiply(this.upright.get("Head"));
    let yaw = 0, pitch = 0;
    if (this.focus) {
      const eyes = l.getWorldPosition(new THREE.Vector3()).add(r.getWorldPosition(new THREE.Vector3())).multiplyScalar(0.5);
      const to = this.focus.clone().sub(eyes).applyQuaternion(turn.clone().invert());
      yaw = Math.atan2(to.x, to.z) / RAD;
      pitch = Math.atan2(to.y, Math.hypot(to.x, to.z)) / RAD;
      if (Math.abs(yaw) > 80 || this.stride.weight > 0.5) yaw = pitch = 0;                  // behind it, or on the way
    }
    if (this.time >= g.next) {                                // small jumps, now and then a glance aside
      const wide = Math.random() < 0.2 ? 8 : 1.5;
      g.aside = [(Math.random() - 0.5) * wide, (Math.random() - 0.5) * wide * 0.5];
      g.next = this.time + 0.7 + 2 * Math.random();
    }
    const slow = 1 - Math.exp(-dt * 5), quick = 1 - Math.exp(-dt * 30);
    g.head[0] += (clamp(yaw * 0.6, -HEAD_YAW, HEAD_YAW) - g.head[0]) * slow;
    g.head[1] += (clamp(pitch * 0.5, -HEAD_PITCH, HEAD_PITCH) - g.head[1]) * slow;
    g.eyes[0] += (clamp(yaw - g.head[0] + g.aside[0], -EYE_YAW, EYE_YAW) - g.eyes[0]) * quick;
    g.eyes[1] += (clamp(pitch - g.head[1] + g.aside[1], -EYE_PITCH, EYE_PITCH) - g.eyes[1]) * quick;
    const about = (q, yaw, pitch, roll = 0) => q.clone()                                    // degrees about q's own axes
      .multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(-pitch * RAD, yaw * RAD, roll * RAD, "YXZ")))
      .multiply(q.clone().invert());
    const drift = Math.sin(this.time * 0.53) * 1.2, tilt = Math.sin(this.time * 0.27) * 1.5;
    for (const [bone, k] of [[neck, 0.4], [head, 0.6]]) {
      this.turnBone(bone, about(turn, (g.head[0] + drift) * k, (g.head[1] + nod) * k, tilt * k));
    }
    const now = head.getWorldQuaternion(new THREE.Quaternion()).multiply(this.upright.get("Head"));
    for (const eye of [l, r]) this.turnBone(eye, about(now, ...g.eyes));
  }
}
