# Apex Coast

<img src="assets/logo.svg" alt="Apex Coast" width="520">

A realistic 3D arcade racer for the browser. Five rivals and 8.8 km of misty north coast road: a harbor town, sea cliffs and a bridge, a fir-covered mountain pass, farmland and a highway, with nitro, drifting and ramps. Race alone or with up to five friends.

The menu has four entries: **Race** against the computer, **Create room**, **Join room**, and **Garage** for your car, paint and name. On a computer they stay in view on every page, and so does the choice of car and paint, in a room too. Drag the car, or press `A` and `D`, to turn it round; its maker's emblem stands behind it. Your name is on your number plates, front and back, and so is every other driver's. Computer drivers draw their cars at random for every race, and in a room everybody drives the one they like, so the same car can turn up more than once. All cars are equally fast: only the bodywork differs. Every race is by day, at golden hour or at night, over one to three laps. Your best lap is kept in the browser, and later laps are timed against it. Each lap ends with its time in large letters, and the start line lights up as you come round to it: orange for a lap, white and chequered for the finish. There your car pulls onto the shoulder and stops by itself with its engine off; the results stay up until 20 seconds after the finish, then the menu returns.

## Play

**[Play it in the browser](https://pahasara2003.github.io/apex-coast/)**: on a computer with a keyboard, or on a phone or tablet.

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
| F | full screen |

### On a phone or tablet

A phone plays in full screen, held sideways; the game asks for it before the menu. The car accelerates by itself.

| Touch | Action |
| --- | --- |
| Arrows, bottom left | steer; the thumb can slide from one to the other |
| Drift / Brake | drifts while you turn, brakes when you go straight, reverses once you stand |
| Nitro | nitro; the blue ring shows how much is left |

Under **Settings** or in the pause menu you can switch from arrows to tilting the phone; Drift / Brake then moves under the left thumb. iPhones do not let web pages fill the screen. There, use Share, then Add to Home Screen, and start the game from its icon, or play in the browser window.

The picture adapts its resolution to the computer. Under **Settings** or in the pause menu, **High** keeps it at 90 % or more at the price of frame rate, and **Smooth** lets it go lower than **Auto** does.

The computer drivers are Mike, Mr. Fring, Heisenberg, Pinkman and Saul. Every race deals out their pace and their places on the grid afresh, and each has good and bad spells on the way, so the one to beat is not always the same.

Drifting, jumps, slipstreaming, close passes and taking rivals out all refill the nitro.

### With friends

1. One person picks **Create room** and shares the code (six letters and numbers) or the link.
2. The others pick **Join room** and type the code, or just open the link.
3. Everybody's car appears on the grid with its name. Whoever opened the room picks the time of day and the laps and starts the race.

Up to six people fit in a room, and every seat without a person gets a computer driver. Names show in the running order, the results and the place chart.

- There is no pause: `P` opens the menu while the race goes on. If somebody leaves, a computer driver takes over their car. If the host leaves, the others race on by themselves and the room closes.
- The browsers connect straight to each other through [PeerJS](https://peerjs.com), whose free public server only introduces them. Players in a room can therefore see each other's IP address, so share links with people you know.
- Some home, mobile, school and office networks block direct connections. Then the race goes through a relay, [Open Relay](https://www.metered.ca/tools/openrelay/) by Metered, with a small free monthly allowance; its login is `HELP` in `js/net.js`. If that fails too, the game says so after 20 seconds, and another network usually helps.

### On screen

- **Timing tower** (top left): running order with each driver's symbol and the badge of their car, and measured gaps to a tenth of a second. Your row is white, the leader's number orange. A green or red arrow marks a place won or lost, a purple dot the fastest lap once a race has more than one.
- **Lap card** (top right): lap time, difference to your best lap, three sectors. Purple is the fastest of anyone, green your own best, yellow slower.
- **Course** (bottom left): map with your position, and below it the place name, distance to go and the height of the road.
- **Name tags**: every other car within 160 m carries its driver's name and emblem on a small glass panel that points down at it. In a pack the panels stand side by side, each with a right-angled line to its own car. A tag fades when a hill or house hides the car.
- **Mirror** (top centre): appears when a car is within 80 m behind you, with its driver's name and the gap. It turns orange when that car is closing in.
- **Speed** (bottom right): revs along the top, gear and speed, engine power, drift angle, slipstream with the distance to the car ahead, throttle, brake and nitro, and the gaps to the cars in front and behind.
- **Tyres** (beside it): load and slip of each wheel, the grip left, and a disc that shows g-force.

The glass panels are drawn by the game, not by CSS: `Glass` in `js/fx.js` finds every element with a `data-glass` attribute and draws a frosted pane behind it from a small blurred copy of the frame. The value is the corner radius in em, or `dial`, `force` or `mirror` for the instruments the shader draws itself.

## How it is built

| File | Job |
| --- | --- |
| `js/track.js` | road spline, banking, ramps, hillsides, racing line |
| `js/physics.js` | 240 Hz car model, collisions, AI drivers, keyboard steering |
| `js/light.js` | sky, sun and mist for each time of day, lamps, headlight beam, the shadows on the far road (worked out once per time of day); every material goes through `tune()` |
| `js/land.js`, `js/nature.js` | terrain in three levels of detail, far mountains, sea; forest and rocks |
| `js/road.js`, `js/town.js`, `js/build.js` | road, bridge, galleries, barriers, signs; houses, shops, farms, lighthouse; the mesh builder both use |
| `js/world.js` | loads the assets and puts the world together |
| `js/car.js`, `js/fx.js`, `js/audio.js` | car models and their materials, side views for the garage; post effects, blending of frames that keeps far detail steady, lighthouse beam, lobby background blur, glass panels, rear-view mirror, lamp and rear light bars, and particles; the engine of each car from recorded or built loops, everything else synthesised |
| `js/governor.js` | picks the internal resolution from frame times; the canvas size never changes |
| `js/timing.js` | gaps, sectors, laps, best-lap comparison |
| `js/net.js` | rooms for racing with friends: seats, names, shared clock, car reports 25 times a second, smoothing |
| `js/touch.js` | pads, tilting and full screen for phones and tablets |
| `js/hud.js` | running order, lap card, map, mirror, instruments, results |
| `js/main.js` | race rules, input, camera, menus |
| `tools/` | Blender and Python scripts that produce `assets/` from the downloaded scans; `cars/` holds the scripts that model the cars, `car.py` made the concept car; `logo.py` draws the logo, `tiles.mjs` photographs the menu's pictures in the running game |

### Cars

`tools/cars/marks.mjs` measures where number plates and badges sit and adds them to `cars.json` as `marks`; run it again after a car model changes. The emblems are in `assets/cars/logos.json`.

`assets/cars/cars.json` lists the cars in menu order, with their measurements in metres (nose towards +z, height from the road, z = 0 midway between the axles). Each has two files: `<id>.glb` (`body_hi`, `wheel_hi`, `caliper`) for the car driven here and `<id>_lo.glb` (`body_lo`, `wheel_lo`) for all others. The light ones load at the start, a full one when it is picked. A new car needs an entry and its two files, no code (`tools/cars/README.md` shows how the others were made); wheels, lamps, flames, collision box, outline and the driver's view follow from them.

`<id>.mp3` holds the engine: short loops at rising revs, on and off throttle, and a few crackles for lifting off. `sound` in `cars.json` says where each one lies: `idle` and `limit` in rpm, `on` and `off` as `[rpm, start, end]` in seconds, `pops` as `[start, end]`. The player in `js/audio.js` fades between neighbours, bends their pitch to the revs, and maps the game's rev range onto that of the real engine. A car without a file gets a synthesised V8.

If the list changes, raise `VERSION` in `js/net.js`, so that two versions never share a room.

## Test

    node test/physics.mjs                    # car behaviour and the bodywork of every car, no browser
    node test/timing.mjs                     # gaps, sectors and laps, no browser
    node test/governor.mjs                   # resolution controller, no browser
    node test/tilt.mjs                       # tilting for every way a phone can be held, no browser
    CHROME=<chromium> node test/sound.mjs    # engine loops, gear changes, distance: rendered silently, needs ffmpeg
    CHROME=<chromium> node test/tags.mjs     # name tags over the cars, message after a pass (server running)
    CHROME=<chromium> node test/touch.mjs    # a phone with several fingers at once (server running)
    node test/net.mjs                        # names, seats, cars, car reports and room rules, no browser
    CHROME=<chromium> node test/friends.mjs  # two players in one room, needs internet (server running)
    CHROME=<chromium> node test/race.mjs     # menus, keys, pause, full race (server running)
    CHROME=<chromium> node test/overlap.mjs  # surfaces that would flicker (server running)
    CHROME=<chromium> node test/live.mjs     # frame rate on this machine

The browser tests need `playwright-core`; set `PW` to a folder that has it in `node_modules`.

## Credits

- Concept car: based on [Car Concept](https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept), © Darmstadt Graphics Group GmbH, original model by Unity Fan, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changed: logos removed, parts merged and simplified, wing, light bar, diffuser and exhausts added.
- The other cars were modelled for this game after dimension drawings of the real ones, without badges. Their names and shapes belong to their makers, who have nothing to do with this game.
- Engine sounds: built by `tools/cars/shared/engine.py` from each engine's firing order and the strength of its tones, measured in recordings of the real cars. Three loops of the Audi are cut from [Audi R8 Idling Reving Backfire](https://freesound.org/people/Jonas_Jocys/sounds/457733/) by Jonas_Jocys, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), changed: cut into loops and levelled.
- Car makers' emblems: outlines from [Simple Icons](https://simpleicons.org) (CC0), coloured in `js/car.js`. The emblems and car names are trademarks of their owners. This is a free fan project without any connection to them, or to the owners of the characters the computer drivers are named after.
- Sky, ground, rock and plant scans: [Poly Haven](https://polyhaven.com), CC0.
- [three.js](https://threejs.org) and [PeerJS](https://peerjs.com), MIT.
- Typefaces, SIL Open Font License, both modified and renamed: Apex Sans from [Mona Sans](https://github.com/github/mona-sans) (fewer weights and characters, plain zero in the tabular figures) and Apex Condensed from Saira (digits of equal width), used on signs. The licence texts are in `assets/fonts/` and `vendor/`.
