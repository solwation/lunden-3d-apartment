"""#3097: the web's badge and caption texts without their emoji.

The badge line (WBP_LundenBasketBadge) and the smart speakers' captions use the engine's UI font, which has no emoji: Slate
logs the missing character and draws a stand-in. The other badge builders already leave the web's emoji out (docs/development/
unreal.md, "badge line"); a text that comes from a contract file goes through `plain`, so the contract keeps the web's own
words. No Unreal import: tests/plain_words_test.py runs without the editor."""
import re

EMOJI = "[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]"
_LEADING = re.compile(EMOJI + r"+\s*")
_REST = re.compile(r"\s*" + EMOJI + "+")


def plain(text):
    """`text` without emoji: "🎈 Skål över molnen!" -> "Skål över molnen!", "🎯 +" -> "+"."""
    return _REST.sub("", _LEADING.sub("", text, count=1) if re.match(EMOJI, text) else text)
