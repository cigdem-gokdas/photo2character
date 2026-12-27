import json
import struct

import pytest

from photo2character import build, cli, doctor, spec


def test_doctor_wants_a_new_enough_blender():
    assert doctor.check("Blender 4.5.1 LTS", True, [])[0][0] == "ok"
    assert doctor.check("Blender 3.6.0", True, [])[0][0] == "fail"
    assert doctor.check("", True, ["face"])[0][0] == "fail"


def test_without_blender_the_message_helps(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(build, "find_blender", lambda: None)
    spec.save(spec.DEFAULT, tmp_path / "recipe.json")
    assert cli.main(["build", str(tmp_path / "recipe.json"), "-o", str(tmp_path / "out")]) == 1
    assert "install 4.2" in capsys.readouterr().err


def test_the_player_is_copied(tmp_path):
    assert {f.name for f in build.give_player(tmp_path / "js")} == {"character.js", "companion.js", "lips.js"}


@pytest.mark.skipif(not build.find_blender(), reason="needs Blender")
def test_a_character_has_a_moving_face_bones_and_motions(tmp_path):
    glb = build.build(spec.assign(spec.DEFAULT, ["hair.tied=braids", "top.kind=dress"]), tmp_path)
    data = glb.read_bytes()
    size = struct.unpack("<I", data[12:16])[0]
    gltf = json.loads(data[20:20 + size])
    assert len(data) < 9e6
    assert {"Idle", "Walk", "Tap", "Flip", "Ok"} <= {a["name"] for a in gltf["animations"]}
    names = {n["name"]: n for n in gltf["nodes"]}
    assert {"Hips", "Head", "LeftEye", "RightHandIndex3"} <= names.keys()
    motions = json.loads(names["character"]["extras"]["photo2character"])["motions"]
    assert motions["Walk"]["loop"] and motions["Walk"]["speed"] > 0 and 0 < motions["Tap"]["touch"] < 1
    shapes = {s for m in gltf["meshes"] for s in m.get("extras", {}).get("targetNames", [])}
    assert {"viseme_PP", "viseme_aa", "viseme_U", "eyeBlinkLeft", "mouthSmileRight"} <= shapes
    assert not any(w for m in gltf["meshes"] for w in m.get("weights", []))          # the face starts at rest
    turns = [gltf["accessors"][x["output"]]["count"] for a in gltf["animations"] if a["name"] == "Walk" for x in a["samplers"]]
    assert max(turns) > 5                                                            # and the motions really move
