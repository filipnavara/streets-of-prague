"""Draw original cabinet wraps, control panels and photovoltaic cells for the locker models.

Run with pipeline/.venv/bin/python assets/furniture/parcel-lockers.py. The frontage graphics
follow the red Prague Střížkov Z-BOX and the white Office Park Pražačka AlzaBox.
"""
from pathlib import Path
import os
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONTS = Path(os.environ.get('PRINT_FONT_DIR', '/System/Library/Fonts/Supplemental'))
atlas = Image.new('RGB', (1024, 1024), 'white')
white, red, blue = '#faf9f4', '#b93228', '#27295b'


def face(size, name='Arial Bold'):
    return ImageFont.truetype(str(FONTS / (name + '.ttf')), size)


def label(draw, point, text, size, colour, name='Arial Bold'):
    draw.text(point, text, font=face(size, name), fill=colour, anchor='lt')


def put(im, x, y):
    # Coordinates on the 512-unit UV grid in furnitureParts. Extend edge colours for mipmaps.
    x, y = 2*x, 2*y
    atlas.paste(im.resize((im.width + 8, im.height + 8)), (x-4, y-4))
    atlas.paste(im, (x, y))


# The installer applies one continuous print across several differently sized doors.
zbox = Image.new('RGB', (712, 432), '#ecebe6')
d = ImageDraw.Draw(zbox)
d.polygon([(18, 8), (702, 8), (702, 404), (683, 423), (8, 423), (8, 21)], fill=red)
# The white open parcel symbol painted beside the wordmark.
d.line([(126, 67), (152, 55), (177, 67), (152, 80), (126, 67), (126, 94),
        (152, 113), (177, 94), (177, 67)], fill=white, width=5, joint='curve')
d.line([(151, 81), (151, 104)], fill=white, width=4)
d.line([(133, 71), (152, 62), (169, 71)], fill=white, width=3)
label(d, (191, 61), 'Zásilkovna', 57, white, 'Arial Narrow Bold')
word = Image.new('RGB', (210, 54), red)
label(ImageDraw.Draw(word), (1, 0), 'Z-BOX', 60, white, 'Arial Narrow Bold')
zbox.paste(word.transpose(Image.Transpose.ROTATE_90), (640, 209))
# Small service pictograms occupy separate groups of doors, as on the street cabinets.
d.ellipse((54, 294, 80, 320), outline=white, width=2)
label(d, (58, 302), '24', 14, white)
d.line([(270, 293), (282, 293), (282, 315), (269, 315), (269, 298)], fill=white, width=2)
d.line([(264, 298), (272, 298)], fill=white, width=2)
d.polygon([(447, 340), (461, 334), (475, 340), (461, 347)], outline=white, width=2)
d.line([(447, 341), (447, 355), (460, 361), (474, 354), (474, 340)], fill=white, width=2)
for x, y, a, b in [(86, 292, 'Nonstop', 'provoz'), (289, 291, 'Rychle', 'a bez front'), (481, 333, 'Podací', 'i výdejní místo')]:
    label(d, (x, y), a, 17, white, 'Arial Narrow Bold')
    label(d, (x, y+18), b, 17, white, 'Arial Narrow Bold')
put(zbox, 3, 3)

alza = Image.new('RGB', (712, 416), '#eeefeb')
d = ImageDraw.Draw(alza)
# The Pražačka bank has a white wrap on the three modules to the left of the terminal.
label(d, (12, 49), 'alza', 54, blue, 'Arial Bold Italic')
label(d, (114, 49), 'Box', 54, '#22232b', 'Arial Bold Italic')
d.line([(209, 49), (238, 49), (238, 91), (209, 91)], fill=blue, width=5)
d.polygon([(242, 48), (265, 39), (265, 102), (242, 93)], fill=blue)
label(d, (84, 199), 'OBJEDNEJ NA', 13, '#414557')
label(d, (83, 218), 'ALZA.CZ', 23, '#23262b')
d.rectangle((4, 273, 264, 309), fill='#f4d831')
label(d, (24, 278), 'VYZVEDNI ZDE', 32, '#191c22', 'Arial Narrow Bold')
label(d, (11, 320), 'JEDNODUŠE     NONSTOP     BEZ ČEKÁNÍ', 13, '#42454a', 'Arial Narrow Bold')
put(alza, 3, 225)

# Touchscreen, card reader, scanner and intercom are set into one screwed-down fascia.
console = Image.new('RGB', (248, 284), '#a2aab0')
d = ImageDraw.Draw(console)
for x in (6, 240):
    for y in (6, 276):
        d.ellipse((x-2, y-2, x+2, y+2), fill='#55636b')
d.rectangle((10, 7, 238, 142), fill='#69747c')
d.rectangle((19, 16, 230, 136), fill='#26343b')
d.rectangle((31, 25, 217, 125), fill='#38584f')
d.rectangle((31, 25, 217, 40), fill='#e9eddf')
label(d, (40, 28), 'alzaBox', 11, blue, 'Arial Bold Italic')
label(d, (48, 57), 'Vyzvednout zásilku', 14, '#f3f6eb')
d.rounded_rectangle((62, 85, 188, 108), 3, fill='#a7c54b')
label(d, (85, 90), 'VYZVEDNOUT', 10, '#253b24')
d.rounded_rectangle((95, 160, 157, 261), 5, fill='#69757c')
d.rectangle((103, 167, 149, 192), fill='#93acad')
for i in range(12):
    x, y = 102 + 12*(i % 3), 202 + 11*(i // 3)
    d.rounded_rectangle((x, y, x+8, y+7), 2, fill='#323c41')
for i, col in enumerate(('#af4740', '#d2ab5a', '#7b9f70')):
    d.rectangle((141, 202+i*13, 150, 211+i*13), fill=col)
d.rounded_rectangle((174, 193, 223, 219), 3, fill='#38434c')
d.line((181, 207, 217, 207), fill='#9a5151', width=2)
for y in range(172, 190, 5):
    for x in range(24, 69, 5):
        d.ellipse((x, y, x+2, y+2), fill='#515c61')
d.ellipse((38, 207, 55, 224), fill='#79858b', outline='#4f5c64', width=2)
put(console, 367, 4)

pad = Image.new('RGB', (112, 142), '#34393b')
d = ImageDraw.Draw(pad)
d.rounded_rectangle((6, 5, 105, 135), 9, outline='#6d7370', width=2)
label(d, (17, 15), 'Z-BOX', 15, '#ededdf')
for i, key in enumerate('123456789×0✓'):
    x, y = 25 + (i % 3)*30, 48 + (i // 3)*23
    d.ellipse((x-10, y-10, x+10, y+10), fill='#565e5e')
    d.text((x, y), key, fill=white, font=face(13), anchor='mm')
put(pad, 367, 156)

panel = Image.new('RGB', (240, 144), '#95a3ae')
d = ImageDraw.Draw(panel)
for j in range(4):
    for i in range(8):
        x, y = 2+30*i, 2+36*j
        d.polygon([(x+3,y), (x+24,y), (x+27,y+3), (x+27,y+28), (x+24,y+31),
                   (x+3,y+31), (x,y+28), (x,y+3)], fill=('#283b50', '#304355')[(i+2*j) % 3 == 0])
        for k in (8, 19):
            d.line((x+k, y+1, x+k, y+30), fill='#66788a')
put(panel, 367, 236)

out = HERE.parents[1] / 'public' / 'parcel-lockers.webp'
atlas.save(out, quality=91, method=6)
print(out, out.stat().st_size)
