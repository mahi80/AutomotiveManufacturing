#!/usr/bin/env bash
# Speaks the narration, levels it, and joins it to the pictures record.js made.
# Result: ../../docs/media/assay-overview.mp4, or assay-for-<film>.mp4 with FILM=<film>, small enough to play inside the GitHub README.
#   FILM=pharma ./voice.sh          the film in films/pharma.json (default: the overview)
#   VOICE=am_michael ./voice.sh     another Kokoro voice (default af_heart)
#   SKIP_SPEECH=1 ./voice.sh        keep the narration.wav that is already there, for example a recorded one
set -euo pipefail
cd "$(dirname "$0")"

export FILM="${FILM:-overview}"
if [ "$FILM" = overview ]; then sound=.; work=out; result=${RESULT:-../../docs/media/assay-overview.mp4}
else sound=out/$FILM; work=out/$FILM; result=${RESULT:-../../docs/media/assay-for-$FILM.mp4}; fi
pictures=$work/$FILM.mp4

if [ -z "${SKIP_SPEECH:-}" ]; then python3 narrate.py "${VOICE:-af_heart}"; fi

# Level the voice to about -17 LUFS and hold peaks under -1.5 dB.
loud=$(ffmpeg -hide_banner -nostats -i "$sound/narration.wav" -af ebur128 -f null - 2>&1 | awk '/Integrated loudness/{f=1} f && $1=="I:"{print $2; exit}')
gain=$(python3 -c "print(round(-17.0 - ($loud), 2))")
ffmpeg -y -loglevel error -i "$sound/narration.wav" -af "volume=${gain}dB,alimiter=limit=0.84:attack=2:release=60:level=disabled,aresample=48000" "$work/voice.wav"

# A smaller picture (GitHub plays files under 10 MB on a free plan), then the voice on top without re-encoding it.
# Main profile and 48 kHz stereo sound, because some phones play nothing else from a chat app.
ffmpeg -y -loglevel error -i "$pictures" -c:v libx264 -preset slower -profile:v main -level 4.0 -b:v 640k -pass 1 -passlogfile "$work/pass" -an -f null /dev/null
ffmpeg -y -loglevel error -i "$pictures" -c:v libx264 -preset slower -profile:v main -level 4.0 -b:v 640k -pass 2 -passlogfile "$work/pass" -pix_fmt yuv420p -an "$work/small.part.mp4"
ffmpeg -y -loglevel error -i "$work/small.part.mp4" -i "$work/voice.wav" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 96k -ac 2 -ar 48000 -movflags +faststart "$work/voiced.part.mp4"
mv "$work/voiced.part.mp4" "$result"
rm -f "$work/small.part.mp4"
ls -l "$result"
