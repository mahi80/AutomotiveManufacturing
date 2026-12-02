#!/usr/bin/env bash
# Speaks the narration, levels it, and joins it to out/overview.mp4.
# Result: ../../docs/media/assay-overview.mp4, small enough to play inside the GitHub README.
#   VOICE=am_michael ./voice.sh     another Kokoro voice (default af_heart)
#   SKIP_SPEECH=1 ./voice.sh        keep the narration.wav that is already here, for example a recorded one
set -euo pipefail
cd "$(dirname "$0")"

if [ -z "${SKIP_SPEECH:-}" ]; then python3 narrate.py "${VOICE:-af_heart}"; fi

# Level the voice to about -17 LUFS and hold peaks under -1.5 dB.
loud=$(ffmpeg -hide_banner -nostats -i narration.wav -af ebur128 -f null - 2>&1 | awk '/Integrated loudness/{f=1} f && $1=="I:"{print $2; exit}')
gain=$(python3 -c "print(round(-17.0 - ($loud), 2))")
ffmpeg -y -loglevel error -i narration.wav -af "volume=${gain}dB,alimiter=limit=0.84:attack=2:release=60:level=disabled,aresample=48000" out/voice.wav

# A smaller picture (GitHub plays files under 10 MB on a free plan), then the voice on top without re-encoding it.
ffmpeg -y -loglevel error -i out/overview.mp4 -c:v libx264 -preset slower -b:v 640k -pass 1 -passlogfile out/pass -an -f null /dev/null
ffmpeg -y -loglevel error -i out/overview.mp4 -c:v libx264 -preset slower -b:v 640k -pass 2 -passlogfile out/pass -pix_fmt yuv420p -an out/small.part.mp4
ffmpeg -y -loglevel error -i out/small.part.mp4 -i out/voice.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 64k -ac 1 -movflags +faststart out/voiced.part.mp4
mv out/voiced.part.mp4 ../../docs/media/assay-overview.mp4
rm -f out/small.part.mp4
ls -l ../../docs/media/assay-overview.mp4
