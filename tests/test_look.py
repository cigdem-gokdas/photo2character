from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from photo2character import look

EXAMPLES = Path(__file__).parent.parent / "examples"


@pytest.fixture(scope="module")
def ayla():
    return look.read(EXAMPLES / "ayla.jpg")


def test_a_portrait(ayla):
    recipe, notes = ayla
    assert recipe["hair"]["length"] == "long" and recipe["beard"] == recipe["glasses"]["kind"] == "none"
    assert (recipe["top"]["kind"], recipe["top"]["sleeves"]) == ("tshirt", "short")
    red, _, blue = (int(recipe["top"]["color"][i:i + 2], 16) for i in (1, 3, 5))
    assert blue > red + 40                                       # a blue shirt
    assert any("legs" in note for note in notes)


def test_a_whole_person():
    recipe, notes = look.read(EXAMPLES / "selin.jpg")
    assert recipe["bottom"]["kind"] == "skirt" and recipe["top"]["pattern"] == "pinstripes" and not notes


def test_a_photo_without_a_face(tmp_path):
    Image.new("RGB", (300, 300), "teal").save(tmp_path / "wall.png")
    with pytest.raises(ValueError, match="no face"):
        look.read(tmp_path / "wall.png")


def test_colours_go_to_lab_and_back():
    colour = np.array([0.8, 0.5, 0.3])
    assert np.allclose(look.from_lab(look.lab(colour)), colour, atol=0.01)


def test_blue_light_does_not_stay_on_the_skin():
    r, g, b = look.skin_tone([0.45, 0.45, 0.75])
    assert r > g > b
