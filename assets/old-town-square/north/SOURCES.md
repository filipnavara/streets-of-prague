# Old Town Square — north frontage

## Coverage and map basis

`build.py` reads these exact OSM building footprints from the checked-in Prague
tile data, using their real address points as the endpoint check:

| Asset | Address and building | OSM footprint |
| --- | --- | --- |
| `north-934` | Staroměstské náměstí 934/5, Schierův dům | `way/34113021` |
| `north-932` | Staroměstské náměstí 932/6, former Prague City Insurance Palace | `way/34113022` |
| `north-930` | Staroměstské náměstí 930/7, former Paulan convent | `way/34113018` |
| `north-929` | Staroměstské náměstí 929/8, Dlouhá endpoint | `way/34113017` |
| `north-609` | Staroměstské náměstí 609/9, U Zlatého slona | `way/34105754` |
| `north-608` | Staroměstské náměstí 608/10, Zlatý kříž | `way/34105751` |

This runs from the short Pařížská return beside St Nicholas (which remains the
separate existing `old-town-mikulas.glb`) across the 934/5–929/8 frontage and
the 609/9 and 608/10 corner houses to the Kinský Palace boundary. It does not
include the east frontage: Kinský Palace and the House at the Stone Bell are
outside this task's north-side coverage.

The visible roof and wall shells are IPR Praha 3D model budov CityGML LOD3,
from `pipeline/.cache/ipr/BD3_Prah_7-1.gml`: 934 uses `_79003`; 932 uses
`_77912` and `_78651` (the adjacent `_78050` was deliberately excluded after
the mapped-overlap audit); 930, 929, 609 and 608 use `_78536`, `_78264`,
`_78469` and `_78813` respectively. The model’s windows, entry arches,
pediments and relief are authored geometry over those surveyed planes.

## Architectural references

- [City of Prague’s Old Town Square history](https://virtualni.praha.eu/squares/old-town-square)
  identifies the former Paulan convent as the surviving historic north-side
  building and the former Prague City Insurance buildings as the replacements.
- [IPR Prague’s architectural register](https://iprpraha.cz/uploads/assets/uap_pdf/UAP_prilohy_k_jevum/14_architektonicky_cenne_stavby_a_soubory_tabulka.pdf)
  records the 1899/1900 Secession neo-Baroque Prague City Insurance building,
  designed by Osvald Polívka, at 932/6.
- [Prague 1’s address register](https://www.praha1.cz/doprava-parkovani-a-uklid/)
  locates 934/5 between Pařížská and Dlouhá.
- `insurance-cartouche.jpg` is a 220 px adapted crop of
  [Městská pojišťovna932—Old Town Square—Prague2010](https://commons.wikimedia.org/wiki/File:M%C4%9Bstsk%C3%A1_poji%C5%A1%C5%A5ovna932-Old_Town_Square-Prague2010.jpg),
  by Ben Skála, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
  It is used only in the small framed cartouche on `north-932`; all openings,
  surrounds, window heads and relief are modelled geometry.

## Rebuild

From the repository root, with the existing Prague survey/map data present:

```sh
uv run --project pipeline python assets/old-town-square/north/build.py
```

The command writes `public/old-town-square/north-*.glb` and regenerates this
directory’s `placement.json`. To rebuild one asset, pass its filename stem, for
example `north-932`.
