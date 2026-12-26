import pytest

from photo2character import cli, spec


def test_what_is_left_out_takes_its_default_and_the_default_stays():
    recipe = spec.complete({"hair": {"length": "long"}})
    assert recipe["hair"]["length"] == "long" and recipe["hair"]["color"] == spec.DEFAULT["hair"]["color"]
    assert spec.DEFAULT["hair"]["length"] == "medium"


@pytest.mark.parametrize("change", ["hair.length=huge", "face.jaw=2", "skin=red", "tail=long", "hair.length"])
def test_wrong_changes_are_refused(change):
    with pytest.raises(ValueError):
        spec.assign(spec.DEFAULT, [change])


def test_a_recipe_survives_its_file(tmp_path):
    recipe = spec.assign(spec.DEFAULT, ["name=Çiğdem", "face.jaw=0.9", "top.color=#ABCDEF"])
    spec.save(recipe, tmp_path / "r.json")
    assert spec.load(tmp_path / "r.json") == recipe
    assert recipe["top"]["color"] == "#abcdef"


def test_every_choice_has_a_setting():
    assert set(spec.CHOICES) <= set(spec.leaves())
    assert all(spec.get(spec.DEFAULT, path) in values for path, values in spec.CHOICES.items())
    assert len(cli.settings().splitlines()) == len(spec.leaves())
