import json
import re
from pathlib import Path

from photo2character import __version__

ROOT = Path(__file__).parent.parent


def test_versions_agree():
    plugin = json.loads((ROOT / "plugin/.claude-plugin/plugin.json").read_text(encoding="utf-8"))
    project = re.search(r'^version = "(.+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M)[1]
    assert plugin["version"] == project == __version__


def test_the_skill_names_what_exists():
    skill = (ROOT / "plugin/skills/photo-to-character/SKILL.md").read_text(encoding="utf-8")
    server = (ROOT / "plugin/mcp/server.py").read_text(encoding="utf-8")
    for tool in re.findall(r"`(\w+_\w+)(?:\(|`)", skill):
        assert f"def {tool}(" in server
    player = (ROOT / "photo2character/player/character.js").read_text(encoding="utf-8")
    for mood in re.search(r"Moods: (.+)\.", skill)[1].split():
        assert f"  {mood}: {{" in player
    motions = (ROOT / "photo2character/blender/motions.py").read_text(encoding="utf-8")
    for motion in re.search(r"Motions: (.+)\.\n", skill)[1].replace("(loops),", "").split():
        assert f'"{motion}"' in motions
