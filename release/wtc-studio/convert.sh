set -eu
ffmpeg=$(python -c "import os,json; print(json.load(open(os.environ['STUDIO']+'/capture.json'))['bin'])")
test -s "$STUDIO/capture.mp4"
mkdir -p "$OUT"
"$ffmpeg" -hide_banner -nostats -y -i "$STUDIO/capture.mp4" -map 0:v -c:v copy -movflags +faststart "$OUT/Preview.mp4"
