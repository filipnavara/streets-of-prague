# East frontage of Old Town Square

This directory models the square-facing run from Dlouha to Celetna, in order:

1. Palac Kinskych, no. 12 (`relation/127987`)
2. Dum U kamenneho zvonu / House at the Stone Bell, no. 13 (`relation/10437481`)
3. Tynska skola / Tyn School, no. 14 (`way/30825032`)
4. Dum U Bileho jednorožce / Trckovsky house, no. 15 (`way/30825030`)

The four cadastral outlines come from the Prague map tile `56_64`. The
corresponding IPR CityGML solids in `BD3_Prah_7-1.gml` are 78900 (Kinský),
79642 (Stone Bell), 79966 and 80000 (Týn School), and 80254 (White Unicorn).
Their roofs, wall planes and courtyard holes determine the model geometry.
The replacement footprint includes the cadastral outline and the surveyed
ground and roof projections. [IPR Praha 3D city model](https://geoportalpraha.cz/data-a-sluzby/clanky-a-projekty/3D-model) · [IPR licence, CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)

The palace windows, portals, balcony and pediments follow the building’s
two angled street façades. The carved window heads and the relief in each
pediment use detail crops from Tadeáš Gregor’s photograph. [Palác Kinských, Prague](https://commons.wikimedia.org/wiki/File:Pal%C3%A1c_Kinsk%C3%BDch,_Prague.jpg) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

Týn School’s twin gables step up in rounded sections above the arcade.
The fresco between its upper windows is cropped from Jiří Novák’s photograph
and fitted to its own raised surround. [Fresco photograph](https://commons.wikimedia.org/wiki/File:Praha-Star%C3%A9_M%C4%9Bsto,_Starom%C4%9Bstsk%C3%A9_n%C3%A1m%C4%9Bst%C3%AD_%C4%8Dp._604,_T%C3%BDnsk%C3%A1_%C5%A1kola,_detail.JPG) · [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) · [Square and building history](https://prague.eu/en/objevujte/old-town-square-staromestske-namesti/)

## Rebuild

From the repository root, with the normal pipeline environment available:

```sh
pipeline/.venv/bin/python assets/old-town-square/east/build.py
```

It writes only `assets/old-town-square/east/placement.json` and the four
`public/old-town-square/east-*.glb` files. Tyn Church is deliberately not in this builder;
its existing landmark remains behind the Tyn School frontage.
