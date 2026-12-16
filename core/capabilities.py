from pathlib import Path

CAPABILITIES_TEXT = Path(__file__).resolve().parent.parent.joinpath("CAPABILITIES.md").read_text(encoding="utf-8")
