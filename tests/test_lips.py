import json
import shutil
import subprocess

import pytest

from photo2character.build import PLAYER

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node")


def js(code: str):
    code = f"import * as lips from {json.dumps((PLAYER / 'lips.js').as_uri())};\nconsole.log(JSON.stringify({code}))"
    return json.loads(subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, check=True).stdout)


def shapes(text, lang):
    return [[p[0] for p in word["phones"]] for word in js(f"lips.split({json.dumps(text)}, '{lang}')")]


def test_turkish_and_english_mouths():
    assert shapes("Merhaba", "tr") == [["PP", "E", "RR", "aa", "PP", "aa"]]
    assert shapes("IŞIK", "tr") == [["I", "CH", "I", "kk"]]
    assert shapes("the fish", "en") == [["TH", "aa"], ["FF", "I", "CH"]]


def test_numbers_are_read_out():
    assert js("[lips.spell(1923, 'tr'), lips.spell(42, 'en')]") == ["bin dokuz yüz yirmi üç", "forty two"]


def test_the_mouth_closes_for_m_and_rests_at_the_end():
    track = "(() => { const w = lips.split('mama', 'tr'); lips.place(w); const t = new lips.LipTrack(w);"
    assert js(track + "return t.at(0.03).viseme_PP })()") > 0.8
    assert js(track + "return t.at(t.end + 0.2) })()") == {}
