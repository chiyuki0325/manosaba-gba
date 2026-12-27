"""Static control guide pages for the title menu."""

from PIL import Image, ImageDraw

from start_menu_mockups import background, center, frame, text
from witch_book_icons import KEY_LETTERS

PINK = (255, 173, 198, 255)
DIM = (231, 222, 214, 255)
MUTED = (222, 189, 198, 255)
PAGES = (
    (
        ("剧情对话", ("AB", "补全 / 翻页 / 推进"), ("L", "查看对话记录"),
         ("长按", "快进"), ("双击", "自动播放，再按停止")),
        ("常用菜单", ("SELECT", "打开魔女图鉴"), ("START", "暂停 / 存读档 / 设置")),
    ),
    (
        ("审判讨论", ("AB", "补全文字 / 推进"), ("\ue001 \ue000 \ue002", "选择异议点"), ("长按", "快进")),
        ("魔女图鉴", ("LR", "切换分类"), ("\ue003 \ue004", "选择条目或地点"), ("A", "查看详情 / 出示")),
    ),
    (
        ("存档与读档", ("LR", "切换存档 / 读档"), ("\ue003", "选择存档位"), ("A", "确认选择")),
        ("画廊与音乐馆", ("\ue003 \ue004", "选择图片或曲目"), ("LR", "向前 / 向后翻页"),
         ("A", "查看图片 / 播放音乐")),
    ),
)


def button(im, x, y, key):
    draw = ImageDraw.Draw(im)
    if key in ("START", "SELECT"):
        half = 3 * len(key) + 3
        draw.rounded_rectangle((x - half, y, x + half, y + 12), 3, "#312931", DIM)
        text(im, x - half + 3, y, key)
        return

    # Leave a clear pixel between the 5x7 letter and the 13px button outline.
    if key in "AB":
        draw.ellipse((x - 6, y, x + 6, y + 12), "#312931", DIM)
    else:
        side = 1 if key == "R" else -1
        a, b = x - 8 * side, x + 8 * side
        draw.polygon([(a, y), (b - 3 * side, y), (b, y + 3), (b, y + 12), (a, y + 12)], "#312931", DIM)
    for j, line in enumerate(KEY_LETTERS[key]):
        for i, bit in enumerate(line):
            if bit == "1":
                draw.point((x + i - 2, y + j + 3), "#fffff7")


def keys(im, y, key):
    if key in ("长按", "双击"):
        text(im, 31, y, key, DIM)
        button(im, 66, y, "R")
    elif key in ("AB", "LR"):
        button(im, 41, y, key[0])
        button(im, 63, y, key[1])
    elif ord(key[0]) >= 0xE000:
        text(im, 52 - sum(3 if c == " " else 6 for c in key), y, key)
    else:
        button(im, 52, y, key)


def section(im, y, title):
    draw = ImageDraw.Draw(im)
    half = 6 * len(title)
    for a, b in ((16, 111 - half), (129 + half, 224)):
        draw.line((a, y + 6, b, y + 6), "#94737b")
        draw.line((a, y + 7, b, y + 7), "#21101a")
        for x in (a, b):
            draw.line((x - 1, y + 6, x + 1, y + 6), MUTED)
            draw.line((x, y + 5, x, y + 7), MUTED)
    text(im, 120 - half, y, title, PINK)


def guide_page(index):
    im = background()
    im.alpha_composite(Image.new("RGBA", im.size, "#0a070c55"))
    frame(im, 42, -1, 156, 22, True)
    center(im, 3, "操作说明")
    text(im, 205, 3, f"{index + 1}/{len(PAGES)}", MUTED)
    y = 20
    for title, *rows in PAGES[index]:
        section(im, y, title)
        y += 15
        for key, label in rows:
            keys(im, y, key)
            text(im, 93, y, label)
            y += 15
        y += 2
    draw = ImageDraw.Draw(im)
    draw.rectangle((0, 142, 239, 159), fill="#100d12")
    draw.line((9, 142, 230, 142), fill="#63424a")
    text(im, 59, 145, "\ue004")
    text(im, 76, 145, "翻页", DIM)
    button(im, 146, 145, "B")
    text(im, 159, 145, "返回", DIM)
    return im.convert("RGB")
