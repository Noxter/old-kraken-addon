from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_statics_card_reserve_count_gold_suffix():
    source = (ROOT / "GuildStaticsUI.lua").read_text(encoding="utf-8")
    assert "local rosterSummary = string.format('%d / %d', filled, size)" in source
    assert "colorWrap(string.format('(+%d)', reserveCount), c.brandGold)" in source
    assert "string.format('%d / %d (+%d)', filled, size, reserveCount)" not in source


if __name__ == "__main__":
    test_statics_card_reserve_count_gold_suffix()
    print("Statics card reserve suffix source checks passed")
