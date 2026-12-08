"""The channel name at the top of every reel (owner's rule: every video from now on)."""
from PIL import Image, ImageDraw, ImageFilter

from compare import W
from perfect_wave import font
import perfect_wave as PW

HANDLE = "@Two_PathsStories"


def tag(im, y=26, alpha=225):
    """draw the channel handle centred at the very top. im: PIL RGBA (returned)."""
    if im.mode != "RGBA":
        im = im.convert("RGBA")
    f = font("Inter-SemiBold.otf", 32)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    PW.spaced(ImageDraw.Draw(sh), W / 2, y + 2, HANDLE, f, (0, 0, 0, 200), 3)
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3)))
    PW.spaced(ImageDraw.Draw(im), W / 2, y, HANDLE, f, (255, 255, 255, alpha), 3)
    return im
