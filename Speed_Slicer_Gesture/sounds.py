"""Short locally synthesised sounds. Prepare once, outside the gameplay loop."""
from array import array
from io import BytesIO
from math import exp, sin, tau
from random import Random
import wave
import pygame as pg

NOTES = {
    "Apple": (630, 420),
    "Mango": (420, 520),
    "Kiwi": (820, 645),
    "Strawberry": (940, 1180),
    "Warning": (523, 784, 1047),
    "Eggplant": (523, 659, 784, 1047, 1568),
}


def synthesise(key):
    notes = NOTES[key]
    chime = key in ("Warning", "Eggplant")
    duration = .29 if chime else .11
    spacing = .13 if key == "Warning" else .071 if chime else .034
    rate = 22050
    samples = [0.] * int(rate*(duration + spacing*len(notes)))
    noise = Random(83)
    for j,freq in enumerate(notes):
        phase = 0
        for i in range(int(rate*duration)):
            t = i/rate
            phase += tau*freq*(1 if chime else .52+1.45*exp(-60*t))/rate
            envelope = min(1,t*450)*exp(-6*t/duration)
            tone = sin(phase)+.18*sin(phase*2)
            if not chime:
                tone += noise.uniform(-.65,.65)*exp(-125*t)
            samples[i+int(j*spacing*rate)] += tone*envelope
    buf = BytesIO()
    with wave.open(buf,"wb") as wav:
        wav.setparams((1,2,rate,0,"NONE",""))
        wav.writeframes(array("h",(round(v*9000) for v in samples)).tobytes())
    buf.seek(0)
    return pg.mixer.Sound(file=buf)
