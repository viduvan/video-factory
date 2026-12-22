import json
from pathlib import Path


def test_review_pack_docu(docu_proj):
    from vf.docu.pipeline import run_docu
    from vf import config
    from vf.review import pack
    run_docu(config.load(docu_proj))
    rv = pack(docu_proj, asr=False)
    info = json.loads((rv / "review.json").read_text())
    vid = info["videos"]["demo_docu_vi.mp4"]
    assert vid["frames"] >= 3 and all(Path(s).exists() for s in vid["sheets"])
    assert vid["loudness"]["integrated_lufs"] is not None
    assert "scenes.json" in info["texts"]
    assert "Review pack" in (rv / "REVIEW.md").read_text()


def test_claude_code_scaffold():
    root = Path(__file__).resolve().parent.parent
    for n in ("fact-checker", "script-editor", "visual-qa", "publish-editor"):
        t = (root / "claude-config" / "agents" / f"{n}.md").read_text()
        assert t.startswith("---") and f"name: {n}" in t and "description:" in t
    assert "$ARGUMENTS" in (root / "claude-config" / "commands" / "review-run.md").read_text()
    json.loads((root / "claude-config" / "settings.json").read_text())
