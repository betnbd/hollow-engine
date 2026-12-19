"""Hand-lettered outlines and corresponding square-sample miniatures.

Spaces outside a silhouette are transparent. Lamp pixels (o, O and *) share
one light source so the ink drawing and pixel drawing flicker in step.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import sin

from ..drawing import mix
from .surface import rgb

PALETTE = {
    ".": "0f1325",
    ":": "1b2034",
    "#": "292739",
    "=": "382c39",
    "s": "34405b",
    "S": "556282",
    "+": "8193ab",
    "w": "bfcede",
    "a": "52303a",
    "b": "784438",
    "c": "a26443",
    "d": "dc9758",
    "g": "edb35f",
    "G": "ffdf84",
    "W": "fff0b2",
    "r": "853e4a",
    "R": "c05649",
    "B": "255673",
    "i": "378e96",
    "t": "2e776d",
    "T": "5dafa1",
    "j": "60e2dc",
    "J": "b9fff6",
    "k": "363661",
    "p": "896cad",
    "P": "d39cdd",
}
LIGHTS = "oO*"


@dataclass(frozen=True)
class Sprite:
    ink: str
    lines: str
    pixels: str


SPRITES = {
    "door": Sprite(
        "c",
        r"""
      .-^-.
    .'__|__'.
   / /  :  \ \
  | |---+---| |
  | | : | : | |
  | |---+---| |
  | | : |  o| |
  | |___|___| |
 _|_|___|___|_|_
""",
        """
       +S+
     +S#S#S+
    Sss:#:ssS
   +s::ccc::s+
  Ss:.cbabb:.sS
  Ss.abcbaba.sS
  +#:bcbabbb:#+
  ss.:sSSSs:.ss
  Ss.bbcabaa.sS
  +s.abbabba.s+
  ss.bbbcbGa.ss
  +s.abbbbbd.s+
  Ss.cbbabbb.sS
  ss.:sSSSs:.ss
  Ss.bcbbbba.sS
  ss.abbabbb.ss
 +Ss.:::::::.sS+
#ss#SSSSSSSSS#ss#
""",
    ),
    "door_open": Sprite(
        "S",
        r"""
      .-^-.
    .'__|__'.
   / /|     \ \
  | |:|     | |
  | | |   . | |
  | |:|     | |
  | |o|     | |
  | |_|_____| |
 _|_/_______\_|_
""",
        """
       +S+
     +S#S#S+
    Sss:#:ssS
   +s::...::s+
  Ss:b.....::sS
  Ss:cb......sS
  +#:ab......#+
  ss:bb......ss
  Ss:ac....i.sS
  +s:bb......s+
  ss:bG......ss
  +s:ab.....:s+
  Ss:bc....::sS
  ss:ab..::::ss
  Ss:cb:::sssSS
  ss:abssssSSss
 +Ss#bSSSSSSSsS+
#ss#S+++++++++#ss
""",
    ),
    "window": Sprite(
        "+",
        r"""
  .-----------.
 /|  *  |    .|\
| |  .  |  *  | |
| |-----+-----| |
| | .   |   . | |
| |_____|_____| |
 '============= '
""",
        """
  dcccccccccccc
 abBBBBBbBBBBBba
 cbBB+BBbBBBBwbc
 cbBBBBBbBBBBBbc
 abBBBwBbB+BBBba
 cbBBBBBbBBBBBbc
 abcccccccccccba
 cbkSSSSbSSSSkbc
 cbkkSSSbSSkkkbc
 abtkkkSbSkktkba
 cbtTtttbtTtttbc
 abbbbbbbbbbbbba
 dccdccddcccdccd
  aaabbbaaaaaaa
""",
    ),
    "chest": Sprite(
        "d",
        r"""
   .-----------.
  /==|=======|==\
 |___|_______|___|
 |   |  [o]  |   |
 |___|_______|___|
  '-------------'
""",
        """
   cddddddddddd
  dccgcccccccgcd
 cgccgbbbbbbbgccg
 bcbGcbbbbbbbGbbb
 bbbGbbbbbbbbGbbb
 GddGdddGGGddGddG
 aaaaabbG.Gbaaaaa
 bbbGbbbgggbbGbbb
 bcbgbbbbbbbbgccb
 bbbgbbbbcbbbgbbb
 dddGddddddddGddd
  aa:::::::::aaa
""",
    ),
    "chest_open": Sprite(
        "d",
        r"""
  .-------------.
  |  |       |  |
  |__|_______|__|
 /  .     *   .  \
|===|===[o]===|===|
|___|_________|___|
 '---------------'
""",
        """
  cddGdddddddGddc
  cbbaaaaaaaaabbc
  gbbbaaabaaaabbb
  cbbbbbbbbbbbbbc
  gaaaaaaaaaaaaag
  dbbbcccccccccbd
 c:::::::::::::::c
 dc::::::Gg:::::cd
gdddgdddGGGdddgdddg
aaaabbabG.Gbbaabbaa
bbcbgbbbgggbbbgbbcb
bbbbgbbbbbbbbbgbbbb
ddddGdddddddddGdddd
 aa:::::::::::::aa
""",
    ),
    "key": Sprite(
        "G",
        r"""
 .-.    _
( o )==|_|
 '-'
""",
        """
 GgG
g:.:G   G
G...dGGGGG
g:.:g  g g
 dGd
""",
    ),
    "lantern": Sprite(
        "g",
        r"""
   .-.
  /___\
 .-===-.
 |: * :|
 |: ^ :|
 '====='
""",
        """
   gcg
  g   g
  c   c
  dcccd
 gcggggg
  aa#aa
 gToooTg
 ctoOotc
 cto*otc
 gTOOOTg
 cbbgbbc
  ddddc
""",
    ),
    "book": Sprite(
        "R",
        r"""
  ________
 / __   /|
/__<>__/ /
|======|/
""",
        """
  gdddddddc
  RrrrrrrRa
 RRrGGggrRb
 RrrgGgrRba
RRrrrrrR#aa
ccccccccsda
cGGGddGWda
bbbbbbbba
""",
    ),
    "book_open": Sprite(
        "W",
        r"""
  ___   ___
 /   \./   \
| === | === |
|..___|___..|
""",
        """
  ddd   ddd
 cWWWWdWWWWc
 cGdGGgGGdGc
bWGggGgGggGWb
bWGGGGgGGGGWb
bGdddGgGdddGb
bdGGGGdGGGGdb
 aaabcgcbaaa
""",
    ),
    "table": Sprite(
        "c",
        r"""
    ___________________
   /  .     .     .   /|
  /__________________/ |
  |====|==========|==|/
   ||  |          | ||
   ||               ||
  _||_             _||_
""",
        """
    cccccccccccccccccccc
   cddddddcddddddcddddcb
   cccccccccccccccccccca
  dcddccccdcdcddddddcdbb
  dccccccccccccccccccbaa
  gddddddgdddddgddddgdbb
  bbbbcbbbcbbbcbbbbbbba
  aaaaaaaaaaaaaaaaaaaa
   cb  a          a cb
   ca  #          # cb
   cb               ca
   ca               cb
  bbc               cbb
  aaa               aaa
""",
    ),
    "chair": Sprite(
        "c",
        r"""
  .-----.
  | | | |
  | | | |
  |_____|
 /_____/|
 ||    ||
_||    ||
""",
        """
  dcccccd
  cbabbac
  b c c b
  c b b c
  b c c b
  c b b c
  bbbbbbc
  dcddccd
 cccccccb
 dccccdcb
 bbaaaaca
 ca    cb
 cb    ca
 bb    bb
""",
    ),
    "bookshelf": Sprite(
        "c",
        r"""
 .-----------------.
 | || \ || | . ||  |
 | ||  \|| | | || /|
 |=================|
 |  /||  .-. |\ || |
 | / || (___)| \|| |
 |=================|
 | || / | || ||  | |
 | ||/  | || || /| |
 |_________________|
""",
        """
 dcddcccccdccccccdd
 caaaaaaaaaaaaaaaab
 cbGB:a:TGb:r::BB:b
 dbRTb:cTGb:r:aTT:b
 cbRTb:cdTb:R:aSTcb
 cbGTb::dTb:R:aGTcb
 dccdccddccccccdccd
 caaaaaaaaaaaaaaaab
 c::b+::ggg::R::T:b
 c::cS::sBs::Rb:Tgb
 c:bBS:sBBBs:gb:TBb
 c:cGS:sSSSs:R:bTgb
 dcdccccccddcccdccd
 caaaaaaaaaaaaaaaab
 c:GT:r:b:BB:GT::rb
 c:RT:r:b:gg:TB:bRb
 c:GTc::b:BB:TB:bGb
 c:RTc::b:gg:TG:bRb
 dccdccdcccdcccdccd
 baaaaaaaaaaaaaaaab
""",
    ),
    "fireplace": Sprite(
        "S",
        r"""
      | .  :   |
      | :  .   |
  .===+========+===.
  |___|____|___|___|
   |  .--------.  |
   | /    (     \ |
   | |   ) )    | |
   | |  ( * )   | |
 __|_|_/_===_\__|_|__
/____________________\
""",
        """
      sSSsSSSSsS
      sss#sss#ss
      SssSSssSSS
      #ss#sssss#
  ccccccccccccccccc
  ddddcdccdccdddcdd
  sSSssSSSSsSSSsSSs
  #sss#ssss#sss#ss#
   SSssSSSssSSssSS
   ss:.........:ss
   SS..:..o....:SS
   ss....oO...:.ss
   sS...oOo.o...Ss
   Ss..ooOooOo..sS
   ss..oO*oO*o..ss
   SS.oO*O*O*Oo.SS
  ss#ccbgRgdcbc:#ss
 SSSSsSSSSsSSSssSSSS
 sss#ssss#sssss#ssss
#ssssSSSSSSSSSSSsssss#
""",
    ),
    "bridge": Sprite(
        "S",
        r"""
   _    _    _    _    _
.-| |--| |--| |--| |--| |--.
|===========================|
|__|___,--._______.--,___|__|
|  |  /    \     /    \  |  |
|__|_/      \___/      \_|__|
""",
        """
  SS    SS   SS   SS    SS
  ss    ss   ss   ss    ss
 S++SSS+++SSS++SSS++SSSS++S
 ssSssssSssssSSssssSsssssSs
+++++++++++++++++++++++++++++
SssSSssSSssSSssSSssSSssSSssSS
ssss#sSSSSs#sss#ssSSSSs#sssss
SSSsSSs::sSSSssSSSs::sSSSsSSS
ssSss:    :sssSSs:    :sssssS
SssS:      :ssss:      :sSSsS
sssS        ssss        ssssS
ssS:        :ss:        :sSss
""",
    ),
    "castle": Sprite(
        "S",
        r"""
             |>
            /|\
   |^|     /___\      |^|
  /___\   |  +  |    /___\
  | + |  _|_____|_   | + |
  |   |_|_|_|_|_|_|__|   |
  |   .  +   .  +   .    |
  |  +    .-^^^-.     +  |
  |      /  .|.  \       |
 _|______|___|___|_______|_
""",
        """
             RRR
             g
            BkB
            Bkk
   r       BkBBk      r
   a      iBBBBBi     a
  BkB     sSSssSs    BkB
 iBBBB    ssoooSs   iBBBB
 sSSSS    ssOooss   sSSSS
 ssOss   SsssssssS  ssOss
 sssss   sssssssss  sssss
 ssSSsSSSSSSSSSSSSSSSsSSs
 ssssssssssssssssssssssss
 sssSSssOssSssssOssSssSss
 sssOssssssSSSSSSsssssOss
 sssssssssS::::::Ssssssss
 ssSsssssS::.a.:::SssSsss
 ssssssssS:..b...:Sssssss
 SSSssSSsS:..b...:SsSSssS
#ssSSssssSsssSssssSsssssSs#
""",
    ),
    "ruins": Sprite(
        "S",
        r"""
     .----.        ___
   __| .  |       / . |
  / .|  __|      |____|_
 |___| /           | :  |
 | . ||            |    |
 |   ||           _|   /_
/___/|_\    ..   /__\_|__\
""",
        """
     sSSSS          SS
     sSssS        sSSS
   SSSssss       sSSss
   SssSssS       sssss
  SsssSSSS       SSSSSS
 sSssss          #ss#ss
 SSSSsS           SsssS
 ssssS:           sssss
 ss#sS:           Sss#s
 ssssSs           ssssS
 sss#S:          tSsssS
 ssssS:         tTSsssSS
SssstTSs    S   SttSsSSSS
ttTsttSS   tst  TtstttssSs
""",
    ),
    "crystal": Sprite(
        "j",
        r"""
      /\
  /\ /| \
 /| \ | / /\
 \|  \|/ /|/
  \___V__/
""",
        """
      J
     Jji
  J  jTiT
 JjTJjTiB
 jtTijTiB J
 BjiijTiBJj
  jiBjTiBiT
  TiBjTBii
   tBBiBB
""",
    ),
    "boat": Sprite(
        "d",
        r"""
                __
   ._____.-----/ /
\==|=====|======/
 \_____________/
""",
        """
                dc
              dbbb
  dcddcccddddcccb
  abbbbccbbbcbbc
gdggGgddgggggddc
 bbbbbbbbcbbbca
  ccccccccccbb
   aaaaaaaaaa
""",
    ),
    "bush": Sprite(
        "T",
        r"""
   .-._ .-.
 .( .  V . )-.
( . '  .  ' . )
 '---.---.---'
""",
        """
    tTt  tt
  tTTttttTTt
 ttBttTTttttTt
TtttBtBttBttttT
ttBtttttttBttBt
 BttBBBtttBBBb
  BBB:B:BB:BB
""",
    ),
}


@lru_cache(maxsize=64)
def rows(kind):
    s = SPRITES[kind]
    lines = s.lines.strip("\n").splitlines()
    pixels = s.pixels.strip("\n").splitlines()
    width = max(map(len, lines + pixels))
    return lines, pixels, width


def draw_sprite(s, e):
    kind = e.kind + "_open" if e.opened and e.kind + "_open" in SPRITES else e.kind
    sprite = SPRITES[kind]
    lines, pixels, width = rows(kind)
    t = e.clock(s.frame.now)
    x, bottom = e.anchor(s.w, s.h, s.w // 2, s.ground - 1)
    if e.kind == "boat":
        x += round(sin(t * 0.82))
    x -= width // 2
    age = s.frame.elapsed - e.start
    flicker = 0.64 + 0.18 * sin(t * 4) + 0.09 * sin(t * 11.7)
    if s.pixels:
        top = (bottom + 1) * 2 - len(pixels)
        for j, row in enumerate(pixels):
            if j * 0.021 > age:
                break
            for i, code in enumerate(row):
                if code == " ":
                    continue
                if code in LIGHTS:
                    c = (19, 17, 31)
                    if e.lit:
                        heat = (
                            flicker
                            + sin(i * 7 + j * 4 - t * 6) * 0.22
                            + LIGHTS.index(code) * 0.27
                        )
                        c = mix((216, 51, 24), (255, 244, 142), heat)
                else:
                    c = rgb(PALETTE[code])
                s.pixel(x + i, top + j, c)
    else:
        top = bottom + 1 - len(lines)
        for j, row in enumerate(lines):
            if j * 0.042 > age:
                break
            for i, ch in enumerate(row.rstrip()):
                if i < len(row) - len(row.lstrip()):
                    continue
                if s.simple and ch in ".,':":
                    ch = " "
                py = min(len(pixels) - 1, 2 * j + 1)
                code = pixels[py][i] if i < len(pixels[py]) else " "
                if ch == " " and code == " ":
                    continue
                shade = PALETTE.get(code, "13121f")
                paper = (
                    bytes(mix(rgb(shade), (8, 11, 24), 0.52)).hex()
                    if s.detail == 4
                    else None
                )
                ink = PALETTE[sprite.ink]
                if ch in ".:,;":
                    ink = "85889b"
                if ch in "*^()" and e.kind in ("lantern", "fireplace"):
                    if not e.lit:
                        ch = " "
                    else:
                        ink = "ffdf87" if flicker > 0.68 else "ff9d50"
                        if ch == "*" and flicker < 0.55:
                            ch = "^"
                elif ch in "*o+":
                    ink = "ffe798" if e.lit or e.kind in ("key", "chest") else "93b9cd"
                if code in LIGHTS and e.lit:
                    paper = "ae5325" if s.detail == 4 else None
                if s.detail == 4 and ch == "=":
                    ch = "═"
                s.cell(x + i, top + j, ch, ink, paper)
    if e.lit and age >= 0.15:
        if e.kind == "crystal":
            s.light(x + width // 2, bottom * 2 - 3, 12, "63f9e7", flicker * 0.64)
        elif e.kind in ("lantern", "fireplace", "castle"):
            s.light(
                x + width // 2,
                bottom * 2 - 3,
                13 if e.kind == "lantern" else 18,
                "ff972f",
                flicker * 0.9,
            )
