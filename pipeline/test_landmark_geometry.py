"""Check the GLB index stream on either side of the unsigned-short limit."""

import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from landmark_colours import parse_glb
from landmark_geometry import Building
from PIL import Image


class LandmarkIndices(unittest.TestCase):
    def test_index_width_and_values(self):
        for count, component, fmt in [(65535, 5123, "<3H"), (65536, 5125, "<3I")]:
            with self.subTest(count=count), tempfile.TemporaryDirectory() as folder:
                mesh = Building(SimpleNamespace(image=Image.new("RGB", (1, 1))))
                mesh.vertices = [(0, 0, 0, 0, 1, 0, 0, 0)] * count
                mesh.indices = [0, 1, count - 1]
                path = Path(folder) / "indices.glb"
                mesh.save(path, "index fixture", "")
                doc, data = parse_glb(path.read_bytes())
                primitive = doc["meshes"][0]["primitives"][0]
                accessor = doc["accessors"][primitive["indices"]]
                view = doc["bufferViews"][accessor["bufferView"]]
                self.assertEqual(accessor["componentType"], component)
                self.assertEqual(struct.unpack_from(fmt, data, view["byteOffset"]), tuple(mesh.indices))
