# Building a car

Every car is a Python script that Blender runs without a window. Work inside the car's folder:

    ../shared/bl model.py                    # builds car.blend and spec.json
    ../shared/bl ../shared/sheet.py          # pictures of it in out/
    python3 ../shared/compare.py             # lays it over a blueprint, prints how well the outlines overlap
    ../shared/bl ../shared/finish.py         # the game files, in game/
    python3 ../shared/engine.py .            # the engine sound, in game/
    python3 ../collect.py                    # copies them to assets/cars and writes cars.json

`compare.py` needs a drawing of your own in `ref/`; `views.json` says where each view lies in it. The drawings the cars were measured against are not in this repository.

**car.blend**: metres, z up, nose towards -y, the car's left is +x, the ground is z = 0, y = 0 midway between the axles. Collections `body`, `wheel` (one front left wheel, centred on its hub) and `caliper`. Objects named `interior...` are left out of the light version. A collection `light` holds a light body of your own, if thinning does not do.

**Materials** are only names, the game brings its own: `m_Paint m_Trim m_Black m_Carbon m_Glass m_Lens m_Accent m_Metal m_Headlight m_Brakelight m_Signal m_Plate m_Rim m_RimEdge m_Disc m_Tyre m_Tread m_Caliper`.

**spec.json**: `name`, `length`, `width` (without mirrors), `height`, `wheelbase`, `front` and `rear` with `x` (hub from the middle), `r` (tyre radius) and `w` (tyre width), `lamps` as `[x0, x1, height, y, half thickness]` and `exhaust` as `[x, y, z]`.

**finish.py** turns surfaces that are inside out, lines sheets that are seen from both sides, bakes how much sky every point sees, thins a light version and writes 16 bit positions and normals. It ends with FINISHED or a list of PROBLEMS.

**engine.py** builds the engine loops from two files in `sound/`: `engine.json` (cylinders, firing order and intervals, which cylinders share a pipe, idle and limiter rpm; `assumed` or `sources` say how sure each fact is) and `orders.json` (how strong each multiple of the crank speed is at several revs, and the noise between them). `orders.py` measures the second one in a recording. The recordings themselves are not in this repository, so three loops of the Audi that were cut from one come out built instead.
