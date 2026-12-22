import numpy as np

from backend_helpers import PYTHON2_DIR  # noqa: F401  (puts Python2/ on the path)
from backend.overlay import _font, draw_caption, wrap


def test_croatian_letters_are_drawn_as_letters():
    font = _font(30)
    missing = bytes(font.getmask("\ue000"))  # what the font draws for a character it does not have
    for letter in "čćđšžČĆĐŠŽ":
        assert bytes(font.getmask(letter)) != missing, letter


def test_long_text_wraps_and_stays_inside_the_picture():
    lines = wrap("riječ " * 60 + "zadnja", _font(30), 600)
    assert len(lines) == 2
    assert lines[-1].endswith("zadnja")
    assert all(_font(30).getlength(line) <= 600 for line in lines)


def test_only_the_caption_area_changes():
    for height, width in ((240, 320), (720, 1280), (1080, 1920)):
        image = np.zeros((height, width, 3), np.uint8)
        draw_caption(image, "Dobar dan, kako ste? Šaljem žutu čašu i đački ruksak.")
        assert image.max() > 50
        assert image[: height // 2].max() == 0
    empty = np.zeros((240, 320, 3), np.uint8)
    assert draw_caption(empty, "  ").max() == 0
