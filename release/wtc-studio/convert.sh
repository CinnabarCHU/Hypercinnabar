set -eu
mkdir -p "$OUT"
ffmpeg=$(python -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())')
test -s "$STUDIO/take.mov"
"$ffmpeg" -hide_banner -loglevel info -i "$STUDIO/take.mov" -filter:v "fps=15,scale=1280:-2:flags=lanczos" -an -pix_fmt yuv420p -c:v libx264 -preset veryfast -crf 23 -movflags +faststart "$OUT/Preview.mp4"
