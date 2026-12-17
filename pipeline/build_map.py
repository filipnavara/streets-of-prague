"""Build one area's map, from nothing or on top of an earlier build, into
public/data/<area>_now. Every step in order; see "Building the map" in
docs/handbook.md for what each does. Runs the same on macOS, Linux and Windows.

    uv run pipeline/build_map.py ujezd            # a few streets under Petřín: start here
    uv run pipeline/build_map.py centrum          # the historic centre
    uv run pipeline/build_map.py praha            # the whole city (hours, tens of GB)
    uv run pipeline/build_map.py ujezd --quick    # without the photo mesh's colours and the landmarks
    uv run pipeline/build_map.py praha --no-fetch # from the sources already downloaded

The terrain and the ground meshes are built with the options the area's current map
was made with, read from its index.json (terrainOptions, tin); a first build takes
DEFAULTS. A map with meshes gets them remade where their ground changed, and one with
the road model gets the road fit across tile edges (road_grades.py) last, after the
final assembly.

--quick leaves out the two steps that read IPR's photorealistic mesh: the roof and
wall colours (mesh_colours.py; for praha a night's run and many GB) and the
landmarks (landmarks.py; needs Blender). The map then differs from the public one
in those colours and has no landmarks.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
AREAS = ("ujezd", "centrum", "praha")
# What a first build of an area uses: index.json's terrainOptions and tin as praha's map has them.
DEFAULTS = {"praha": ({"dense": True, "survey_scan": True, "scan_deck_ends": True, "tin": True, "step_lines": True},
                      {"road": True})}
TIN_DEFAULTS = {"tol": 0.1, "loose": 0.25, "lidar": True}  # (tin_tiles.py's TOL, LOOSE, and the LiDAR on)


def map_options(area, data=None):
    """The terrain and mesh options of the area's current map, from its index.json, or DEFAULTS
    for a first build: (terrainOptions, tin settings or None for a map without meshes)."""
    index = (data or HERE.parent / "public" / "data") / f"{area}_now" / "index.json"
    if not index.exists():
        return DEFAULTS.get(area, ({"dense": True}, None))
    built = json.loads(index.read_text(encoding="utf-8"))
    tin = {k: v for k, v in (built.get("tin") or {}).items() if k not in ("tiles", "format")}
    return built.get("terrainOptions") or {"dense": True}, tin or None


def terrain_flags(options):
    """ipr_terrain.py's flags that build a terrain with these recorded options."""
    out = []
    for name, value in options.items():
        if name == "ground_blocks" or value is False:
            continue  # (worked out again on every build; a False option is the flag left out)
        if name == "dense":
            continue  # (the default)
        if name == "survey_scan" and value:
            out.append("--survey-scan")
        elif value is True:
            out.append("--" + name.replace("_", "-"))
        else:
            raise SystemExit(f"The current map's terrain was built with {name}={value!r}, which build_map.py "
                             f"doesn't repeat: run ipr_terrain.py by hand (docs/rebuilding-the-map.md)")
    if options.get("dense") is False:
        out.append("--coarse")
    return out


def mesh_flags(tin):
    """tin_tiles.py's flags for meshes made as these recorded settings say."""
    out = ["--road-model", "--road-refused", "--road-ribbons"] if tin.get("road") else []
    if tin.get("lidar") is False:
        out.append("--no-lidar")
    for name in ("tol", "loose"):
        if name in tin and tin[name] != TIN_DEFAULTS[name]:
            out += [f"--{name}", str(tin[name])]
    return out


def steps(area, quick, fetch=True, options=None):
    """The commands, in order, each a list of arguments after `uv run`. options: what
    map_options gives (read from the map when left out)."""
    terrain, tin = options or map_options(area)
    out = [["fetch_sources.py"]] if fetch else []
    out += [["build_parking.py", area],
           # The layers, kept in .cache/layers/<area>/; --resume skips what is already up to date.
           ["build_tiles.py", area, "--resume", "--no-assemble"],
           ["ipr_buildings.py", area, "--resume", "--no-assemble"]]
    if not quick:
        # The colours go into the IPR buildings, so those are made again after them.
        out += [["mesh_colours.py", area, "--resume"],
                ["ipr_buildings.py", area, "--resume", "--no-assemble"]]
    out += [["ipr_terrain.py", area, *terrain_flags(terrain), "--resume", "--no-assemble"],
            ["--group", "cover", "ground_cover.py", "build", area, "--no-assemble"],
            ["ipr_greenery.py", "build", area, "--no-assemble"],
            ["ipr_utility.py", "build", area, "--no-assemble"],
            ["--group", "cover", "tram_beds.py", "build", area, "--no-assemble"]]
    if area == "praha":
        # The tree sizes are measured on assembled tiles.
        out += [["--group", "cover", "young_woods.py", "build", area, "--no-assemble"],
                ["layers.py", area],
                ["--group", "cover", "tree_sizes.py", "build", area, "--no-assemble"]]
    out.append(["layers.py", area, "--strict"])
    if tin is not None:
        # The meshes whose ground changed (all of them, if made with other settings); then the
        # road fit across tile edges, which an assembly undoes, so after the last one.
        out.append(["tin_tiles.py", area, "--stale", *mesh_flags(tin)])
        if tin.get("road"):
            out.append(["python", "road_grades.py", area])
    # Those marked read the OSM extract with pyosmium where the osmium command isn't installed.
    for step, osmium in (("build_signals", 0), ("build_river", 0), ("build_lines", 0), ("build_metro", 0),
                         ("build_trains", 1), ("build_buses", 0), ("build_footfall", 0), ("build_lamps", 0),
                         ("build_bikes", 0), ("build_terraces", 0), ("build_shops", 1), ("build_addresses", 1),
                         ("build_street_furniture", 1), ("build_traffic_signs", 1), ("build_crossings", 1),
                         ("build_districts", 0)):
        out.append([*(["--with", "osmium"] if osmium else []), f"{step}.py", area])
    if (HERE / ".cache" / "osm" / f"{area}.osm.pbf").exists():
        out.append(["build_power.py", area])
    if not quick:
        out.append(["landmarks.py", area])
    return out


def missing_tools(quick):
    """What a build needs on the PATH and doesn't find, as lines to print."""
    out = []
    if not shutil.which("osmium"):
        out.append("osmium isn't on the PATH (brew install osmium-tool, apt install osmium-tool, "
                   "or on Windows conda install -c conda-forge osmium-tool)")
    mac_blender = Path("/Applications/Blender.app/Contents/MacOS/Blender")  # where landmarks.py also looks
    if not quick and not (os.environ.get("BLENDER") or shutil.which("blender") or mac_blender.exists()):
        out.append("Blender isn't on the PATH and $BLENDER isn't set (needed for the landmarks; "
                   "--quick leaves them out)")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("area", choices=AREAS)
    ap.add_argument("--quick", action="store_true", help="leave out the photo mesh's colours and the landmarks")
    ap.add_argument("--no-fetch", action="store_true", help="use the sources already downloaded, without fetch_sources.py")
    args = ap.parse_args()

    problems = missing_tools(args.quick)
    if problems:
        print("Can't build yet:", *problems, sep="\n  ", file=sys.stderr)
        sys.exit(2)
    uv = shutil.which("uv") or "uv"
    started = time.monotonic()
    terrain, tin = map_options(args.area)
    print(f"Terrain options: {' '.join(terrain_flags(terrain)) or '(the defaults)'}")
    print(f"Meshes: {' '.join(mesh_flags(tin)) or '(the defaults)'}" if tin is not None else "Meshes: none")
    for step in steps(args.area, args.quick, not args.no_fetch, (terrain, tin)):
        print(f"\n==> uv run {' '.join(step)}", flush=True)
        t = time.monotonic()
        code = subprocess.run([uv, "run", *step], cwd=HERE).returncode
        if code == 3 and step[0] == "tin_tiles.py":
            print("    (some tiles' road model still disagrees with a neighbour's at their edge: "
                  "acceptable, the road fit and the road gate judge the result)")
            code = 0
        if code:
            print(f"\nStopped: uv run {' '.join(step)} failed (exit code {code}). Fix it and run this "
                  "again; the steps already done are kept.", file=sys.stderr)
            sys.exit(code)
        print(f"    done in {time.monotonic() - t:.0f} s", flush=True)
    data = Path("public") / "data" / f"{args.area}_now"
    print(f"\nBuilt {args.area} in {(time.monotonic() - started) / 60:.0f} min: {data}")
    print("Check it:  node scripts/check-data-format.mjs public/data")
    print(f"Play it:   npm run dev, then http://localhost:5191/?area={args.area}")


if __name__ == "__main__":
    main()
