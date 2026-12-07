"""Voice-over for a video: one clip per line, each placed at its time on one track.

usage: python3 narrate.py [voice]                ->  narration.wav (24 kHz mono), clips/NN.wav, and a timing report
       FILM=pharma python3 narrate.py [voice]    ->  the same for films/pharma.json, under out/pharma/

Needs `pip install kokoro-onnx soundfile` and, in this folder, kokoro-v1.0.onnx and voices-v1.0.bin
from https://github.com/thewh1teagle/kokoro-onnx/releases (tag model-files-v1.0).
The voice is synthetic (Kokoro, Apache-2.0). To record a person instead, read the lines at the same
times and save the result as narration.wav.
"""
import json
import os
import sys

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

TOTAL = 103.8      # length of the overview, seconds
MAX_SPEED = 1.06   # a line that needs more than this is too long: shorten the text instead

# The overview. (start in the video, latest end, text). Scene starts and caption times are in record.js.
# Each line is spoken while its caption or card is on screen and uses the words shown there,
# cut down where reading them all would take longer than the picture lasts.
LINES = [
    # 01 title, 0.0
    (0.6, 3.8, "Assay. Verified industrial know-how."),
    # 02 the gap, 4.0
    (4.5, 10.5, "AI models have read every quality textbook. They have never investigated a real failure."),
    # 03 fastener plant, 10.8
    (11.1, 15.7, "We built a virtual plant. Every machine writes records, as a real one does."),
    (15.9, 19.5, "Production, quality, maintenance and shipping, lot by lot."),
    # 04 hidden fault, 19.8
    (20.1, 24.7, "Then we hide a fault. An oven fails at night, and eight lots wait too long."),
    (24.9, 27.2, "Yet every release test still passes."),
    # 05 investigation, 27.4
    (27.75, 31.9, "An example investigation starts from the customer complaint alone."),
    (32.2, 36.2, "It pulls records, rules causes out and finds the fault."),
    (36.6, 41.1, "The simulator planted the fault, so it can score any investigation exactly."),
    # 06 moulding plant, 41.2
    (41.6, 46.0, "A second plant: injection moulding. Scrap climbs at the press overnight."),
    (46.2, 49.5, "Rejects pass the limit, and nobody stops the press."),
    (49.9, 52.5, "The cause: a skipped mould service."),
    # 07 camera check, 52.8
    (53.3, 57.5, "A camera check outlines short shots, burn marks and flash."),
    # 08 for AI labs, 57.8
    (58.4, 65.1, "AI labs get a plant their models can investigate, a hidden fault, and an exact score."),
    # 09 for manufacturers, 65.4
    (65.7, 76.5, "Manufacturers: your closed investigations become exercises like these. Each time a lab licenses them, you earn, and you get free copilots and audit readiness."),
    # 10 Quality X-ray, 76.8
    (77.2, 84.7, "The first step is a free Quality X-ray. Share closed cases, and in two weeks see what keeps recurring, and what it costs."),
    # 11 share as they are, 85.0
    (85.2, 91.35, "Share records as they are: PDFs, spreadsheets, scans, photos. We anonymise them on your site."),
    # 12 your data stays yours, 91.4
    (91.9, 97.5, "Your data stays yours. You approve every batch, and you can withdraw any record."),
    # 13 closing, 97.8
    (98.3, 103.4, "Assay. The first fifteen partners join as founding partners."),
]


def script(film=None):
    """The lines of a film, its length in seconds, and the folder its sound goes in.

    The overview's lines are above. Any other film keeps them in films/<film>.json, beside the pictures:
    each scene's "say" holds (start, latest end, text) counted from the start of that scene.
    """
    film = film or os.environ.get("FILM", "overview")
    if film == "overview":
        return LINES, TOTAL, "."
    with open(f"films/{film}.json", encoding="utf-8") as f:
        scenes = json.load(f)["scenes"]
    lines, at = [], 0.0
    for scene in scenes:
        lines += [(round(at + start, 2), round(at + end, 2), text) for start, end, text in scene.get("say", [])]
        at += scene["dur"]
    return lines, round(at, 2), f"out/{film}"


def soften(x, knee=0.5, top=0.72):
    """Rounds off the few sharp pulses (hard consonants) that stand far above the rest of the voice."""
    mag = np.abs(x)
    over = mag > knee
    y = x.copy()
    y[over] = np.sign(x[over]) * (knee + (top - knee) * np.tanh((mag[over] - knee) / (top - knee)))
    return y


def main(voice="af_heart"):
    lines, total, folder = script()
    kokoro = Kokoro("kokoro-v1.0.onnx", "voices-v1.0.bin")
    os.makedirs(f"{folder}/clips", exist_ok=True)
    rate = 24000
    track = np.zeros(int(total * rate), dtype=np.float32)
    ok = True
    for n, (start, end, text) in enumerate(lines, 1):
        room, speed = end - start, 1.0
        audio, rate = kokoro.create(text, voice=voice, speed=speed, lang="en-us")
        if len(audio) / rate > room:
            speed = min(MAX_SPEED, len(audio) / rate / room * 1.01)
            audio, rate = kokoro.create(text, voice=voice, speed=speed, lang="en-us")
        length = len(audio) / rate
        fits = length <= room
        ok &= fits
        audio = soften(audio.astype(np.float32))
        edge = int(0.012 * rate)                      # 12 ms fades, so no clip starts or ends on a click
        audio[:edge] *= np.linspace(0, 1, edge)
        audio[-edge:] *= np.linspace(1, 0, edge)
        sf.write(f"{folder}/clips/{n:02d}.wav", audio, rate)
        a = int(start * rate)
        track[a:a + len(audio)] += audio[:len(track) - a]
        print(f"{n:02d}  {start:6.1f}s  {length:5.2f}s of {room:4.1f}s  speed {speed:.2f}  {'ok      ' if fits else 'TOO LONG'}  {text[:64]}")
    sf.write(f"{folder}/narration.wav", track, rate)
    print(f"peak {float(np.abs(track).max()):.2f}  spoken {sum(len(t.split()) for _, _, t in lines)} words in {total} s  " + ("all lines fit" if ok else "SOME LINES DO NOT FIT"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
