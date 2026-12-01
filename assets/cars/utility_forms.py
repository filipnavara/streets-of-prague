"""Pressed steel panels, loading doors and steps on the street vans and pickup."""

import math

from mathutils import Vector

from sedan_surfaces import lerp, smooth


def divisions(n):
    return [i / n for i in range(n + 1)]


def cargo_sides(car, panel, side, normal):
    """The Transit has a high, bevelled swage. The smaller van has a milder pressing
    and a domed shoulder. Only the kerb side has a sliding cargo door."""
    compact = car.kind == "smallvan"
    slider = side < 0
    cut = 0.52 if compact else 0.49
    bays = [(0, cut), (cut, 1)] if slider else [(0, 1)]
    for start, end in bays:
        def pressing(u, v):
            along = lerp(start, end, u)
            p = Vector(panel(along, v))
            # The lower corners of the Transit pressing turn up and out towards the pillars.
            corner = (1 - smooth(u / 0.16)) + smooth((u - 0.84) / 0.16)
            bottom = (0.08 + 0.035 * corner) if compact else (0.16 + 0.10 * corner)
            inset = smooth((u - 0.035) / 0.054) * smooth((0.965 - u) / 0.054)
            inset *= smooth((v - bottom) / 0.11) * smooth((0.94 - v) / 0.065)
            p.y += side * ((0.016 if compact else 0.027) * math.sin(math.pi * v)
                           - (0.022 if compact else 0.046) * inset)
            return p

        across = sorted(set(divisions(12)) | {0.034, 0.059, 0.091, 0.909, 0.941, 0.966})
        up = sorted(set(divisions(10)) | {0.08, 0.15, 0.19, 0.245, 0.285, 0.875, 0.905, 0.942})
        car.patch("Paint", across, up, pressing, normal)

        if slider and start == 0:
            # The strip of daylight above and behind the moving leaf continues below the waist.
            car.patch("DoorSeam", divisions(12), [0, 1],
                      lambda t, v: pressing(lerp(0.021, 0.994, t), 0.960 + 0.010 * v) + Vector((0, side * 0.003, 0)), normal)
            car.patch("DoorSeam", [0, 1], divisions(12),
                      lambda t, v: pressing(0.990 + 0.010 * t, 0.965 * v) + Vector((0, side * 0.003, 0)), normal)
        if slider and start == cut:
            # The channel begins at the back edge of the moving leaf. Its raised
            # painted cover casts a line above the dark slot that the runner slides in.
            channel = 0.085 if compact else 0.139
            for mat, low, high, proud in (("RubStrip", -0.020, 0.016, 0.008), ("Paint", 0.012, 0.046, 0.020)):
                def rail(t, v):
                    inset = 0.038 * (1 - v) if mat == "Paint" else 0
                    u = lerp(0.012, 0.88 - inset, t)
                    p = pressing(u, channel + lerp(low, high, v) + 0.025 * smooth((t - 0.86) / 0.14))
                    p.y += side * (0.003 + proud * (1 - 0.55 * v) * smooth(t / 0.025) * smooth((1 - t) / 0.04))
                    return p
                car.patch(mat, divisions(20), [0, 0.25, 1], rail, normal)

    if slider:
        rear, front = panel(cut, 0)[0], panel(0, 0)[0]
        axle = min(car.axles)
        def door_bottom(x):
            r = car.arch + 0.034
            if abs(x - axle) < r:
                return max(car.station(x)[2] + 0.072, car.radius + math.sqrt(r * r - (x - axle) ** 2))
            return car.station(x)[2] + 0.072

        def on_body(x, z, proud):
            return (x, side * (car.side_width(x, z) + proud), z)

        car.patch("DoorSeam", [0, 1], divisions(18),
                  lambda u, v: on_body(rear + 0.009 * u, lerp(door_bottom(rear), car.belt(rear), v), 0.005), normal)
        car.patch("DoorSeam", divisions(40), [0, 1],
                  lambda u, v: on_body(lerp(rear, front, u), door_bottom(lerp(rear, front, u)) + 0.008 * v, 0.006), normal)
        # Recess and a bridge handle, horizontally mounted just behind the cab.
        for mat, length, height, proud in (("DoorSeam", 0.192, 0.065, 0.007), ("RubStrip", 0.153, 0.026, 0.035)):
            def handle(t, v):
                x = front - 0.135 + length * (t - 0.5)
                z = car.belt(x) - 0.074 + height * (v - 0.5) * (0.46 + 0.54 * math.sin(math.pi * t))
                return on_body(x, z, 0.003 + proud * (0.2 + 0.8 * math.sin(math.pi * t)) * (1 - 0.25 * v))
            car.patch(mat, divisions(8), [0, 0.25, 0.8, 1], handle, normal)

    # Break the moulding at panel joints so the front section moves with the cab door.
    a = min(car.axles) + car.arch + 0.065
    b = max(car.axles) - car.arch - 0.07
    cuts = sorted({a, b, *(x for x in car.shut_lines if a < x < b)})
    rear = panel(cut, 0)[0]
    if slider and a < rear < b:
        cuts = sorted([*cuts, rear])
    for low, high in zip(cuts, cuts[1:]):
        if high - low < 0.045:
            continue
        def moulding(t, v):
            x = lerp(low + 0.014, high - 0.014, t)
            runout = smooth((x - a) / 0.13) * smooth((b - x) / 0.13)
            width = (0.044 if compact else 0.094) * (0.62 + 0.38 * runout)
            z = (0.70 if compact else 0.63) + width * (v - 0.5) + (0.0 if compact else 0.035) * (1 - runout)
            proud = 0.005 + (0.015 if compact else 0.024) * runout * math.sin(math.pi * v)
            return (x, side * (car.side_width(x, z) + proud), z)
        door = 1 + int(side < 0) if low >= min(car.shut_lines) and high <= max(car.shut_lines) else 0
        car.patch("RubStrip", divisions(10), [0, 0.18, 0.62, 1], moulding, normal, door)


def cargo_doors(car, surface, back):
    compact = car.kind == "smallvan"
    split = 0.31 if compact else 0.50
    for a, b in ((0, split), (split, 1)):
        def leaf(u, v):
            p = Vector(surface(lerp(a, b, u), v))
            if not compact:
                # The blind windows are stamped into the rear doors of the high van.
                bottom = 0.10 + 0.16 * (1 - smooth(u / 0.29) + smooth((u - 0.71) / 0.29))
                p.x += 0.035 * smooth((u - 0.12) / 0.07) * smooth((0.88 - u) / 0.07) * smooth((v - bottom) / 0.09) * smooth((0.94 - v) / 0.08)
            return p
        if compact:
            car.window(leaf, back, 0, (0.072, 0.085, 0.09), 10, 7)
        else:
            car.patch("Paint", divisions(20), divisions(14), leaf, back)

    def proud(u, v, depth):
        return Vector(surface(u, v)) + back.normalized() * depth
    for u in (0.048, split, 0.952):
        car.patch("DoorSeam", [0, 1], divisions(16), lambda t, v: proud(u + 0.006 * (t - 0.5), 0.965 * v, 0.004), back)
    # The upper hinge leaves sit on the door jambs, outside the rear glass/pressing.
    for u in (0.060, 0.940):
        car.patch("DarkChrome", [0, 1], [0, 0.25, 0.8, 1],
                  lambda t, v: proud(u + 0.018 * (t - 0.5), 0.38 + 0.066 * v, 0.006 + 0.010 * math.sin(math.pi * v)), back)
    car.patch("RedLens", divisions(8), [0, 1], lambda u, v: proud(0.400 + 0.20 * u, 0.946 + 0.033 * v, 0.007), back)
    if compact:
        # A single wiper is parked on the wider door.
        car.patch("RubStrip", divisions(9), [0, 1], lambda t, v: proud(0.39 + 0.32 * t, 0.18 + 0.10 * t + 0.019 * v, 0.007), back)
        car.patch("RubStrip", divisions(5), [0, 1], lambda t, v: proud(0.38 + 0.17 * t, 0.10 + 0.132 * t + 0.016 * v, 0.016), back)


def pickup_width(car, x, h):
    # A full-size box has pronounced shoulders above its wheel tubs. The step
    # below the cab window runs out into the front wing and resumes on the bed.
    proximity = min(abs(x - axle) for axle in car.axles)
    wing = 0.033 * math.exp(-((proximity / 0.67) ** 4)) * smooth((h - 0.25) / 0.20) * smooth((0.94 - h) / 0.23)
    shoulder = 0.016 * smooth((h - 0.70) / 0.12) * smooth((1 - h) / 0.13)
    # The cab ends a little ahead of the independent load box.
    gap = math.exp(-(((x - car.bed_joint) / 0.023) ** 2))
    return (wing + shoulder) * smooth(min(abs(x - e) for e in car.shut_lines) / 0.08) - 0.032 * gap


def pickup_step(car, side):
    # The textured board has bevelled ends and is supported from under the fixed sill.
    a = min(car.axles) + car.arch + 0.09
    b = max(car.axles) - car.arch - 0.08
    width = max(car.station(x)[0] for x in (a, b))
    for x in (a + 0.33, b - 0.30):
        car.block((x, side * (width - 0.017), 0.396), (0.094, 0.16, 0.082), "Trim")
    for mat, y0, z0, y1, z1 in (
        ("RubStrip", -0.047, 0.403, 0.079, 0.403), ("DarkChrome", 0.079, 0.403, 0.110, 0.383),
        ("RubStrip", 0.110, 0.383, 0.096, 0.348), ("Trim", 0.096, 0.348, -0.045, 0.349),
    ):
        def surface(t, v):
            taper = 0.25 + 0.75 * smooth(min(t, 1 - t) / 0.09)
            return (lerp(a, b, t), side * (width - 0.047 + (lerp(y0, y1, v) + 0.047) * taper), lerp(z0, z1, v))
        car.patch(mat, divisions(24), [0, 1], surface, Vector((0, side * (z0 - z1), y1 - y0)))
