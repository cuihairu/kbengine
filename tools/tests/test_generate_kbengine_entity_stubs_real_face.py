import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def load_module():
    spec = importlib.util.spec_from_file_location(
        "generate_kbengine_entity_stubs", ROOT / "tools" / "generate_kbengine_entity_stubs.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["generate_kbengine_entity_stubs"] = module
    spec.loader.exec_module(module)
    return module


SKILL_SLOT_IMPL = '''# -*- coding: utf-8 -*-
class weapon_skill_slot_list(object):
    def __init__(self):
        self._slots = []
        self._count = 0

    def createObjFromDict(self, dictData):
        inst = weapon_skill_slot_list()
        inst._slots = list(dictData.get("slot_list", []))
        inst._count = int(dictData.get("count", 0))
        return inst

    def getDictFromObj(self, obj):
        return {"slot_list": list(obj._slots), "count": obj._count}

    def isSameType(self, obj):
        return isinstance(obj, weapon_skill_slot_list)


weapon_skill_slot_list_inst = weapon_skill_slot_list()
'''

POSITION_IMPL = '''# -*- coding: utf-8 -*-
class position(object):
    def __init__(self):
        self._dict = {"x": 0.0, "y": 0.0, "z": 0.0}

    def createObjFromDict(self, dictData):
        inst = position()
        inst._dict = {"x": dictData.get("x", 0.0), "y": dictData.get("y", 0.0), "z": dictData.get("z", 0.0)}
        return inst

    def getDictFromObj(self, obj):
        return dict(obj._dict)

    def isSameType(self, obj):
        return isinstance(obj, position)


position_inst = position()
'''

TYPES_XML = '''<root>
  <SKILL_SLOT>
    FIXED_DICT
    <Properties>
      <slot_list><Type>ARRAY<of>UINT32</of></Type></slot_list>
      <count><Type>UINT32</Type></count>
    </Properties>
    <implementedBy>SKILL_SLOT_DATA.weapon_skill_slot_list_inst</implementedBy>
  </SKILL_SLOT>
  <POSITION>
    FIXED_DICT
    <Properties>
      <x><Type>FLOAT</Type></x>
      <y><Type>FLOAT</Type></y>
      <z><Type>FLOAT</Type></z>
    </Properties>
    <implementedBy>POSITION_DATA.position_inst</implementedBy>
  </POSITION>
</root>
'''


class GenerateEntityStubsRealFaceTests(unittest.TestCase):
    def setUp(self):
        self.module = load_module()
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "entity_defs").mkdir(parents=True)
        (self.tmp / "user_type").mkdir(parents=True)
        (self.tmp / "entity_defs" / "types.xml").write_text(TYPES_XML, encoding="utf-8")
        (self.tmp / "user_type" / "SKILL_SLOT_DATA.py").write_text(SKILL_SLOT_IMPL, encoding="utf-8")
        (self.tmp / "user_type" / "POSITION_DATA.py").write_text(POSITION_IMPL, encoding="utf-8")

        self.registry = self.module.TypeRegistry(self.tmp / "entity_defs" / "types.xml")
        self.registry.load()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_resolve_rename_form(self):
        resolution = self.module.resolve_impl_real_face(
            self.registry, "SKILL_SLOT_DATA.weapon_skill_slot_list_inst"
        )
        self.assertEqual(resolution.real_class, "weapon_skill_slot_list")
        by_name = {f.name: f for f in resolution.fields}
        self.assertEqual(by_name["_slots"].wire_key, "slot_list")
        self.assertEqual(by_name["_count"].wire_key, "count")

    def test_resolve_pack_form(self):
        resolution = self.module.resolve_impl_real_face(
            self.registry, "POSITION_DATA.position_inst"
        )
        self.assertEqual(resolution.real_class, "position")
        self.assertEqual([f.name for f in resolution.fields], ["_dict"])
        self.assertIsNone(resolution.fields[0].wire_key)

    def test_wire_face_expands_inline_array(self):
        blocks = "\n".join(self.module.render_typed_dict_blocks(self.registry, ["SKILL_SLOT", "POSITION"]))
        self.assertIn("class SKILL_SLOT(TypedDict):", blocks)
        self.assertIn("    slot_list: list[int]", blocks)
        self.assertIn("    count: int", blocks)

    def test_real_face_emit_rename_and_pack(self):
        blocks = "\n".join(self.module.render_typed_dict_blocks(self.registry, ["SKILL_SLOT", "POSITION"]))
        self.assertIn("class weapon_skill_slot_list(TypedDict):", blocks)
        self.assertIn("    _slots: list[int]", blocks)
        self.assertIn("    _count: int", blocks)
        self.assertIn("class position(TypedDict):", blocks)
        self.assertIn("    _dict: POSITION", blocks)

    def test_bad_implemented_by_returns_none(self):
        self.assertIsNone(self.module.resolve_impl_real_face(self.registry, "bad.value.extra"))
        self.assertIsNone(self.module.resolve_impl_real_face(self.registry, "MISSING.symbol"))


if __name__ == "__main__":
    unittest.main()
