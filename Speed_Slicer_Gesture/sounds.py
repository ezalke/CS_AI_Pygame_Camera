"""Short locally synthesised sounds. Prepare once, outside the gameplay loop."""
from array import array
from io import BytesIO
from math import exp, sin, tau
from random import Random
import wave
import pygame as pg

NOTES = {
    "Apple": (610, 895),
    "Mango": (344,),
    "Kiwi": (850, 610, 720),
    "Strawberry": (940, 1180),
    "Orange": (490, 590, 740, 880),
    "Pear": (670, 1005),
    "Watermelon": (154, 225, 120),
    "Pineapple": (1090, 730, 580),
    "Warning": (523, 784, 1047),
    "Eggplant": (523, 659, 784, 1047, 1568),
}


# Note duration, spacing, noise, pitch fall and second harmonic.
PROFILES = {
    "Apple":      (.095,.022,.98,1.12,.30),  # crisp crunch
    "Mango":      (.220,.000,.15,2.1,.05),   # soft plop
    "Kiwi":       (.085,.033,.55,.72,.42),  # tiny seed clicks
    "Strawberry": (.112,.061,.12,.48,.08),  # high double pop
    "Orange":     (.100,.022,.72,.26,.09),  # rising fizz
    "Pear":       (.175,.047,.06,.08,.23),  # hollow bell
    "Watermelon": (.210,.036,.67,1.2,.15),  # low splash
    "Pineapple":  (.120,.048,.45,.52,.56),  # bright rattle
}


def synthesise(key):
    notes = NOTES[key]
    chime = key in ("Warning", "Eggplant")
    if chime:
        duration, spacing = .29, .13 if key == "Warning" else .071
        grain, sweep, harmonic = 0, 0, .18
    else:
        duration, spacing, grain, sweep, harmonic = PROFILES[key]
    rate = 22050
    samples = [0.] * int(rate*(duration + spacing*(len(notes)-1)))
    noise = Random(83)
    for j,freq in enumerate(notes):
        phase = 0
        for i in range(int(rate*duration)):
            t = i/rate
            phase += tau*freq*(1 if chime else .72+sweep*exp(-7*t/duration))/rate
            envelope = min(1,t*450)*exp(-6*t/duration)
            tone = sin(phase)+harmonic*sin(phase*2)
            if not chime:
                tone += noise.uniform(-grain,grain)*exp(-32*t)
            samples[i+int(j*spacing*rate)] += tone*envelope
    buf = BytesIO()
    with wave.open(buf,"wb") as wav:
        wav.setparams((1,2,rate,0,"NONE",""))
        wav.writeframes(array("h",(round(v*7200) for v in samples)).tobytes())
    buf.seek(0)
    return pg.mixer.Sound(file=buf)
