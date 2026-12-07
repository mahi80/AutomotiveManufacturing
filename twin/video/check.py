"""Plays the clips to a speech-to-text model and prints what it heard next to the script.

usage: python3 check.py <folder with a sherpa-onnx Whisper model>          (FILM=pharma for films/pharma.json)
       (for example sherpa-onnx-whisper-base.en from https://github.com/k2-fsa/sherpa-onnx/releases, tag asr-models)
A machine check only: it catches a wrong or swallowed word, not an odd tone. A person must listen too.
"""
import glob
import re
import sys

import numpy as np
import sherpa_onnx
import soundfile as sf

from narrate import script

SAME = {"molding": "moulding", "mold": "mould", "anonymize": "anonymise", "anonymized": "anonymised", "15": "fifteen", "co pilots": "copilots", "a say": "assay", "pdf": "pdfs",
        "ai": "a i", "gmp": "g m p", "nda": "n d a", "qms": "q m s", "8d": "eight d", "8ds": "eight ds", "8": "eight", "10": "ten", "11": "eleven", "5": "five",
        "50": "fifty", "100": "a hundred", "1": "one", "2": "two", "x ray": "xray", "license": "licence"}


def words(text):
    text = re.sub(r"[^a-z0-9' ]+", " ", text.lower().replace("-", " "))
    for a, b in SAME.items():
        text = re.sub(rf"\b{a}\b", b, text)
    return text.split()


def main(folder):
    one = lambda pattern: sorted(glob.glob(f"{folder}/{pattern}"), key=len)[0]
    rec = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=one("*-encoder.onnx"), decoder=one("*-decoder.onnx"), tokens=one("*-tokens.txt"))
    differ = 0
    lines, _, sound = script()
    for n, (_, _, text) in enumerate(lines, 1):
        audio, rate = sf.read(f"{sound}/clips/{n:02d}.wav", dtype="float32")
        quiet = np.zeros(int(0.3 * rate), dtype=np.float32)   # without a lead-in the model invents sounds
        stream = rec.create_stream()
        stream.accept_waveform(rate, np.concatenate([quiet, audio, quiet]))
        rec.decode_stream(stream)
        heard = stream.result.text.strip()
        same = words(heard) == words(text)
        differ += not same
        print(f"{n:02d} {'same  ' if same else 'DIFFER'}  {heard}")
        if not same:
            print(f"   script:  {text}")
    print("lines that differ:", differ)
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
