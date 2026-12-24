# Saltline

A realistic 3D arcade racer for the browser. Five rivals and 8.8 km of misty north coast road: a harbor town, sea cliffs and a bridge, a fir-covered mountain pass, farmland and a highway, with nitro, drifting and ramps.

Pick the paint, the time of day (day, golden hour or night) and one to three laps. Your best lap is kept in the browser, and later laps are timed against it. The results stay up for 20 seconds, then the menu returns.

## Play

**[Play it in the browser](https://pahasara2003.github.io/saltline/)**: a keyboard and a graphics chip from the last few years are enough.

To run your own copy:

    python3 -m http.server 4321

Then open <http://localhost:4321>. It needs a server because browsers block modules opened straight from disk.

| Key | Action |
| --- | --- |
| W / S or up / down | accelerate, brake and reverse |
| A / D or left / right | steer |
| Space | handbrake, starts a drift |
| Shift | nitro |
| C, R, M, P | camera, back on the road, mute, pause |
| T | timing tower: gap to the car ahead, or to the leader |

Drifting, jumps, slipstreaming, close passes and taking rivals out all refill the nitro.

### On screen

- **Timing tower** (top left): running order with measured gaps to a tenth of a second. Your row is white, the leader's number orange. A green or red arrow marks a place won or lost, a purple dot the fastest lap once a race has more than one.
- **Lap card** (top right): lap time, difference to your best lap, three sectors. Purple is the fastest of anyone, green your own best, yellow slower.
- **Course** (bottom left): map with your position, and below it the place name, distance to go and the height of the road.
- **Dial** (bottom right): revs outside, nitro inside, brake and throttle at the foot, with speed and gear in the middle. The small disc beside it shows g-force.

The glass panels are drawn by the game, not by CSS: `Glass` in `js/fx.js` finds every element with a `data-glass` attribute and draws a frosted pane behind it from a small blurred copy of the frame. The value is the corner radius in em, or `dial` or `force` for the round instruments.

## How it is built

| File | Job |
| --- | --- |
| `js/track.js` | road spline, banking, ramps, hillsides, racing line |
| `js/physics.js` | 240 Hz car model, collisions, AI drivers, keyboard steering |
| `js/light.js` | sky, sun and mist for each time of day, lamps, headlight beam, the shadows on the far road (worked out once per time of day); every material goes through `tune()` |
| `js/land.js`, `js/nature.js` | terrain in three levels of detail, far mountains, sea; forest and rocks |
| `js/road.js`, `js/town.js`, `js/build.js` | road, bridge, galleries, barriers, signs; houses, shops, farms, lighthouse; the mesh builder both use |
| `js/world.js` | loads the assets and puts the world together |
| `js/car.js`, `js/fx.js`, `js/audio.js` | car materials; post effects, blending of frames that keeps far detail steady, lighthouse beam, lobby background blur, glass panels, lamp and rear light bars, and particles; synthesised sound |
| `js/governor.js` | picks the internal resolution from frame times; the canvas size never changes |
| `js/timing.js` | gaps, sectors, laps, best-lap comparison |
| `js/hud.js` | running order, lap card, map, instruments, results |
| `js/main.js` | race rules, input, camera, menus |
| `tools/` | Blender and Python scripts that produce `assets/` from the downloaded scans |

## Test

    node test/physics.mjs                    # car behaviour, no browser
    node test/timing.mjs                     # gaps, sectors and laps, no browser
    node test/governor.mjs                   # resolution controller, no browser
    CHROME=<chromium> node test/race.mjs     # menus, keys, pause, full race (server running)
    CHROME=<chromium> node test/overlap.mjs  # surfaces that would flicker (server running)
    CHROME=<chromium> node test/live.mjs     # frame rate on this machine

The browser tests need `playwright-core`; set `PW` to a folder that has it in `node_modules`.

## Credits

- Car: based on [Car Concept](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept), © Darmstadt Graphics Group GmbH, original model by Unity Fan, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed: logos removed, parts merged and simplified, wing, light bar, diffuser and exhausts added.
- Sky, ground, rock and plant scans: [Poly Haven](https://polyhaven.com), CC0.
- [three.js](https://threejs.org), MIT. Icons for the time of day: [Lucide](https://lucide.dev), ISC.
- Typefaces, SIL Open Font License, both modified and renamed: Saltline Sans from [Mona Sans](https://github.com/github/mona-sans) (fewer weights and characters, plain zero in the tabular figures) and Saltline Condensed from Saira (digits of equal width), used on signs. The licence texts are in `assets/fonts/` and `vendor/`.
