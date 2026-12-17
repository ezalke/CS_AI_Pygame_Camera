"""Cached fruit artwork and animated slices, drawn locally with Pygame."""
from functools import lru_cache
import math
import pygame as pg
from game import SHAPES

# Skin shadow, skin, cut flesh, juice
PALETTE = {
    "Apple": ("#9f2044","#fa4059","#fff1c0","#ff7286"),
    "Kiwi": ("#986039","#b58049","#b2e643","#d6ff83"),
    "Mango": ("#e76b18","#ffb51c","#ffe16a","#ffae1c"),
    "Strawberry": ("#ac1848","#fa3854","#ffadb2","#ff597f"),
    "Orange": ("#d85709","#ff9224","#ffdb84","#ffbd4e"),
    "Pear": ("#71a12e","#c8e552","#fff6ce","#d9f683"),
    "Watermelon": ("#12674c","#35bf70","#ff4d66","#ff8294"),
    "Pineapple": ("#bf6d13","#f4ad26","#ffec83","#ffe176"),
    "Eggplant": ("#502488","#9349de","#fff4cf","#cb92ff"),
}


@lru_cache(None)
def sprite(kind, radius, cut=False):
    img = pg.Surface((400,400), pg.SRCALPHA)
    dark, skin, flesh, juice = PALETTE[kind]

    def dot(col,x,y,r):
        pg.draw.circle(img,col,(200+x,200+y),r)

    def poly(col,points):
        pg.draw.polygon(img,col,[(200+x,200+y) for x,y in points])

    def ellipse(col,x,y,w,h,angle=0):
        leaf = pg.Surface((w,h),pg.SRCALPHA)
        pg.draw.ellipse(leaf,col,leaf.get_rect())
        leaf = pg.transform.rotate(leaf,angle)
        img.blit(leaf,leaf.get_rect(center=(200+x,200+y)))

    for shade, inset, dy in ((dark,0,0),(skin,5,-4)):
        for x,y,r in SHAPES[kind]:
            dot(shade,x,y+dy,r-inset)
    if cut or kind == "Kiwi":
        for x,y,r in SHAPES[kind]:
            dot(flesh,x,y,r-13)
        if kind == "Kiwi":
            ellipse("#f1ffba",0,0,45,86)
            for i in range(16):
                a = i * math.pi / 8
                ellipse("#30441b",round(43*math.cos(a)),round(58*math.sin(a)),8,16,90-math.degrees(a))
        elif kind == "Orange":
            for i in range(8):
                a = i * math.pi / 4
                poly("#ff851b", [(round(d*math.cos(t)),round(d*math.sin(t)))
                      for t,d in [(a,13),(a-.34,69),(a,74),(a+.34,69)]])
        elif kind == "Pineapple":
            dot("#f2b631",0,12,30)
            dot("#ffe55a",0,12,21)
        elif kind == "Watermelon":
            for x,y in ((-62,4),(-32,-36),(-24,35),(26,-28),(51,23),(72,-8)):
                ellipse("#471837",x,y,11,21,25)
        elif kind == "Mango":
            ellipse("#ffa922",0,2,60,146,26)
        elif kind == "Strawberry":
            poly("#fff2d7",[(-36,-54),(36,-54),(0,71)])
        else:
            for x,y in ((-31,28),(-14,46),(20,11),(9,33)):
                ellipse("#773c27" if kind == "Apple" else "#bd955e",x,y,10,19,28)
    elif kind == "Orange":
        for i in range(24):
            a = i * 2.4
            d = math.sqrt(i)*17
            dot("#eb7116",round(d*math.cos(a)),round(d*math.sin(a)),4)
        ellipse("#48ac52",31,-92,78,31,-15)
        ellipse("#ffd38b",-45,-45,47,18,47)
    elif kind == "Pear":
        poly("#8b562a",[(-10,-89),(2,-134),(18,-148),(24,-134),(6,-90)])
        ellipse("#36a658",-26,-114,67,25,-32)
        ellipse("#effda6",-44,14,21,54,-24)
        for x,y in ((31,79),(50,57),(42,42),(18,64),(-18,96)):
            dot("#95b333",x,y,4)
    elif kind == "Watermelon":
        for x in (-67,-25,25,67):
            h = 70 if abs(x)>40 else 82
            bend = 19 if x>0 else -19
            poly("#157a4b",[(x,-h),(x+bend,-32),(x+bend+6,16),
                            (x,h),(x+bend-18,20),(x+bend-22,-20)])
        ellipse("#88efa5",-56,-43,54,15,28)
    elif kind == "Pineapple":
        for y in range(-56,97,32):
            for x in range(-60+(y//32%2)*20,61,40):
                if abs(x)>40 and (y< -25 or y>70):
                    continue
                poly("#cf7716",[(x-17,y-6),(x,y+5),(x+17,y-6),(x,y+15)])
                dot("#ffe16a",x,y-4,5)
        for dx,dy in ((-84,-130),(83,-135),(-47,-168),(48,-165),(0,-188)):
            poly("#299456" if dx else "#72d645",[(0,-66),(dx//2-20,-111),(dx,dy),(dx//2+20,-109)])
    elif kind == "Eggplant":
        poly("#48ba70",[(5,-99),(25,-115),(56,-113),(81,-84),(64,-57),(47,-84),(23,-53),(21,-82),(-3,-70)])
        poly("#89df68",[(28,-99),(35,-131),(59,-147),(74,-137),(52,-121),(47,-96)])
        ellipse("#ca8ffd",-56,28,19,64,-36)
        dot("#f1daff",-76,55,8)
    elif kind == "Strawberry":
        for y,n in ((-38,4),(-5,5),(28,4),(59,2)):
            for i in range(n):
                ellipse("#ffe09e",round((i-(n-1)/2)*29),y,9,16)
        for a in (-65,-25,25,65):
            ellipse("#57cd64",round(a*.54),-81,25,78,a)
        dot("#b5f265",0,-86,14)
    elif kind == "Apple":
        poly("#88492e",[(-6,-55),(3,-124),(20,-124),(6,-56)])
        ellipse("#70d34b",39,-109,69,31,27)
        ellipse("#ff9b9c",-48,-48,44,23,44)
        dot("#fff3dd",-67,-24,8)
    elif kind == "Mango":
        ellipse("#ff8720",41,60,109,62,-15)
        ellipse("#ffda54",-27,-36,87,124,21)
        ellipse("#fff5be",-49,-58,44,16,54)
        ellipse("#65cd55",19,-112,81,30,31)
    return pg.transform.smoothscale(img,(4*radius,4*radius))


@lru_cache(None)
def halves(kind,r):
    img = sprite(kind,r,True)
    return tuple(img.subsurface((i*2*r,0,2*r,4*r)) for i in range(2))


def burst(screen,item,t):
    x,y,r = item.x,item.y,item.radius
    juice = PALETTE[item.kind][3]
    if t < .16:
        pg.draw.circle(screen,juice,(round(x),round(y)),round(r+155*t),max(1,round(4-22*t)))
    for sign,part in zip((-1,1),halves(item.kind,r)):
        piece = pg.transform.rotozoom(part, -sign*137*t, max(.05,1-(t/.55)**3))
        pos = (x+sign*(r+105*t),y-170*t+510*t*t+sign*28*t)
        screen.blit(piece,piece.get_rect(center=pos))
    for i in range(14):
        angle = i * 2.4
        d = r*.7 + t*(98+37*(i%5))
        pos = round(x+d*math.cos(angle)),round(y+d*math.sin(angle)+t*t*197)
        pg.draw.circle(screen,juice if i%3 else "#fff5ca",pos,max(1,round((4+i%4)*(1-t/.55))))
