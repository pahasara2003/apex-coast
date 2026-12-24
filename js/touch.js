// Phones and tablets: thumbs or tilting instead of keys, and the whole screen for the game. The car accelerates by itself; one pad brakes, or drifts while you turn.
const $ = i => document.getElementById(i), root = document.documentElement, ask = root.requestFullscreen || root.webkitRequestFullscreen, app = matchMedia('(display-mode: standalone), (display-mode: fullscreen)');
export const touch = { on: matchMedia('(pointer: coarse)').matches, tilt: null }, small = () => touch.on && Math.min(screen.width, screen.height) < 600;
export const canFill = !!ask && !!(document.fullscreenEnabled ?? document.webkitFullscreenEnabled), filled = () => !!(document.fullscreenElement || document.webkitFullscreenElement);
let asked = false, waived = false;                                                                             // asked: the change came from our own button; waived: play without the full screen
export async function fill(on = !filled()) {
  if (!canFill) return false; if (on === filled()) return true; asked = true; try { await (on ? ask.call(root, { navigationUI: 'hide' }) : (document.exitFullscreen || document.webkitExitFullscreen).call(document)); } catch { return asked = false; }
  if (on && touch.on) try { await screen.orientation.lock('landscape'); } catch { } return true;                // where the lock is missing, #turn asks for it
}
// A phone plays in full screen only. iPhones give it to no web page, but do give it to one started from the home screen, so there the gate explains that and lets you through.
export function gate() { const b = document.body.classList; b.toggle('touch', touch.on); b.toggle('phone', small()); b.toggle('nofill', !canFill); $('gate').hidden = !small() || filled() || app.matches || waived; }
export const covered = () => !$('gate').hidden || small() && innerHeight > innerWidth;
export function watch(changed) {
  document.addEventListener(root.requestFullscreen ? 'fullscreenchange' : 'webkitfullscreenchange', () => { const own = asked; asked = false; gate(); changed(own); }); app.addEventListener('change', gate);
  $('enterfull').onclick = async () => { if (!await fill(true)) waived = true; gate(); }; gate();
}

export function pads(keys) {
  const pad = (id, key) => { const e = $(id); e.onpointerdown = q => { q.preventDefault(); e.setPointerCapture(q.pointerId); keys.add(key); e.classList.add('held'); }; e.onlostpointercapture = () => { keys.delete(key); e.classList.remove('held'); }; };
  pad('padnitro', 'ShiftLeft'); pad('padbrake', 'Pad'); $('hud').oncontextmenu = e => e.preventDefault();
  const e = $('padsteer'); let finger = null, mid = 0; const put = side => { for (const [k, i] of [['KeyA', 0], ['KeyD', 1]]) { i === side ? keys.add(k) : keys.delete(k); e.children[i].classList.toggle('held', i === side); } }, turn = q => put(q.clientX > mid ? 1 : 0);
  e.onpointerdown = q => { q.preventDefault(); if (finger !== null) return; finger = q.pointerId; e.setPointerCapture(finger); const r = e.getBoundingClientRect(); mid = r.left + r.width / 2; turn(q); };        // the thumb may slide from one arrow to the other
  e.onpointermove = q => { if (q.pointerId === finger) turn(q); }; e.onlostpointercapture = q => { if (q.pointerId === finger) { finger = null; put(-1); } };
}

// Tilting like a steering wheel: how far the horizon leans on the screen, whichever way round the phone is held
export function lean(beta, gamma, angle) { const r = Math.PI / 180, b = beta * r, g = gamma * r, a = angle * r; return Math.asin(Math.max(-1, Math.min(1, Math.cos(a) * Math.cos(b) * Math.sin(g) + Math.sin(a) * Math.sin(b)))) / r; }
export const wheel = deg => Math.sign(deg) * Math.min(1, Math.max(0, Math.abs(deg) - 2.5) / 20);               // 2.5 degrees of play, full lock at 22.5
let felt = false; const feel = e => { if (e.gamma === null || e.beta === null) return; felt = true; touch.tilt = wheel(lean(e.beta, e.gamma, screen.orientation?.angle ?? window.orientation ?? 0)); };
export async function tilting(on) {                                                                             // call from a tap: iPhones ask for permission. Says whether tilting works
  removeEventListener('deviceorientation', feel); touch.tilt = null; felt = false; document.body.classList.toggle('tilt', on); if (!on) return true;
  try { const D = window.DeviceOrientationEvent; if (D?.requestPermission && await D.requestPermission() !== 'granted') throw 0; addEventListener('deviceorientation', feel); await new Promise(ok => setTimeout(ok, 700)); if (felt) return true; } catch { }
  await tilting(false); return false;
}
