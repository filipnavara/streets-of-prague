# Old Town Square: south perimeter

`build.py` rebuilds the square-facing houses from Štorch House at the Celetná
corner, past House at the Minute, and along the numbered south-west row to
the short Melantrichova corner frontage. Every replacement starts from the
current OSM parcel ring in `public/data/praha_now/tiles/`; IPR CityGML roof
triangles from `BD3_Prah_7-1` retain the surveyed roof profile.

Run from the repository root:

```sh
uv run --project pipeline python assets/old-town-square/south/build.py
```

This writes `public/old-town-square/south-perimeter.glb`, the loader placement
in `placement.json`, and the audit list in `coverage.txt`.

The Town Hall aggregate `_80697` stays outside this asset. Its neighbouring
unnumbered tower parcels are already 76–89% covered by that survey building.
House at the Minute is deliberately included: its OSM parcel has only 5.3%
overlap with `_80697` and is instead represented by IPR `_81166`.

## References

- IPR Praha, 3D model budov / CityGML, CC BY 4.0: surveyed roof planes and
  measured placement.
- [Prague City Tourism: Old Town Square](https://prague.eu/cs/objevujte/staromestske-namesti/): house sequence and south-west corner identities.
- [Sudek Project: 1945 view of Štorch, Stone Lamb and Stone Table](https://www.sudekproject.cz/s12707n): façade proportions and the three-house order.
- [Štorch House](https://sudekproject.cz/storchuv-dum): painted facade and corner massing.
- [Štorch House, St Wenceslas detail](https://commons.wikimedia.org/wiki/File:Haus_zum_Storch_-_St.Wenzel.jpg), `Haus zum Storch - St.Wenzel.jpg`, Wolfgang Sauber, CC BY-SA 3.0.
- [House at the Minute detail](https://commons.wikimedia.org/wiki/File:Prague_Praha_2014_Holmstad_The_House_at_the_Minute_Minutthuset_-_5.JPG), Øyvind Holmstad, CC BY-SA 3.0.
- [Dům U Kamenného stolu](https://www.archmap.cz/cs/objekt/689): opening rhythm and historic fabric.

The defining Wenceslas horseman and Minute sgraffito use two licensed, local
detail crops. They are small panels placed within rebuilt façades, not whole
façade photographs. Window recesses, jambs, sills, string courses and gables
are mesh geometry so the frontage reads at pavement level.
