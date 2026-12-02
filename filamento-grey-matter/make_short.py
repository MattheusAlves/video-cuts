"""Render a Filamento Grey Matter print Short from local media."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

TRACKS = {
    "Channel beat": "channel-beat.m4a",
    "Midnight keys · lo-fi": "midnight-keys.m4a",
    "Arcade run · electronic": "arcade-run.m4a",
    "Ambient glass · atmospheric": "ambient-glass.m4a",
}

# Total duration, reveal hold, accent color and foreground color grade.
STYLES = {
    "Classic · 24s": (24, 3, "orange", "null"),
    "Fast cut · 15s": (15, 2, "cyan", "eq=contrast=1.08:saturation=1.15"),
    "Slow reveal · 36s": (36, 5, "wheat", "eq=contrast=0.96:saturation=0.85"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timelapse", type=Path)
    parser.add_argument("--name", default="The finished print")
    parser.add_argument("--hook", default="Can you guess the print?", help="Opening caption")
    parser.add_argument("--reveal", type=Path, help="Optional final video or still image")
    parser.add_argument("--music", type=Path, help="Defaults to the channel's original beat")
    parser.add_argument("--track", choices=TRACKS, default=next(iter(TRACKS)))
    parser.add_argument("--style", choices=STYLES, default=next(iter(STYLES)))
    parser.add_argument("--output", type=Path, help="Defaults to <input>-short.mp4 in the current folder")
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent
    bundled = folder.parent / "filmanto-grey-matter" / ".render-tools"
    ffmpeg = shutil.which("ffmpeg") or next(bundled.rglob("ffmpeg*.exe"), None)
    if not ffmpeg:
        parser.error("Install FFmpeg with drawtext and libx264, and add it to PATH.")
    output = (args.output or Path(args.timelapse.stem + "-short.mp4")).resolve()
    music = args.music or folder / TRACKS[args.track]
    length, hold, accent, grade = STYLES[args.style]
    build = length - hold - 0.75
    title_time = length - hold - 2
    if output.exists():
        parser.error(f"Output already exists: {output}")
    for path in [args.timelapse, music, args.reveal]:
        if path and not path.is_file():
            parser.error(f"Missing input: {path}")

    # Read duration from FFmpeg itself so ffprobe is optional.
    import re
    info = subprocess.run([ffmpeg, "-hide_banner", "-i", args.timelapse],
                          capture_output=True, text=True, errors="replace")
    match = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info.stderr)
    if not match:
        parser.error("Could not read the timelapse duration.")
    hours, minutes, seconds = map(float, match.groups())
    duration = hours * 3600 + minutes * 60 + seconds
    if duration <= 0:
        parser.error("Timelapse must contain video.")
    inputs = ["-i", args.timelapse.resolve(), "-stream_loop", "-1", "-i", music.resolve()]
    if args.reveal:
        inputs += ["-i", args.reveal.resolve()]

    def layout(stream, timing, label):
        return (f"{stream}{timing},fps=24,setsar=1,split[front{label}][back{label}];"
                f"[back{label}]scale=108:192:force_original_aspect_ratio=increase,"
                f"crop=108:192,boxblur=8,eq=brightness=-0.16:saturation=0.6,"
                f"scale=1080:1920,setsar=1[canvas{label}];"
                f"[front{label}]scale=1080:1920:force_original_aspect_ratio=decrease:"
                f"force_divisible_by=2,setsar=1,{grade}[image{label}];"
                f"[canvas{label}][image{label}]overlay=(W-w)/2:(H-h)/2,setsar=1[{label}]")

    teaser = max(0, duration - 2.5)
    end = ("[2:v]", "setpts=PTS-STARTPTS") if args.reveal else (
        "[0:v]", f"trim=start={max(0, duration - 0.25)},setpts=PTS-STARTPTS")
    parts = [
        layout("[0:v]", f"trim=start={teaser},setpts=PTS-STARTPTS,tpad=stop_mode=clone:"
               "stop_duration=1,trim=duration=0.75", "hook"),
        layout("[0:v]", f"setpts={build / duration:.9f}*(PTS-STARTPTS),fps=24,"
               f"tpad=stop_mode=clone:stop_duration={build},trim=duration={build}", "build"),
        layout(end[0], end[1] + f",fps=24,tpad=stop_mode=clone:stop_duration={hold},trim=duration={hold}", "end"),
    ]
    font = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/segoeuib.ttf"
    fontarg = "fontfile='" + font.as_posix().replace(":", "\\:") + "'"
    def caption(file, size, color, y, when="1"):
        return (f"drawtext={fontarg}:textfile={file}:expansion=none:fontsize={size}:"
                f"fontcolor={color}:x=(w-tw)/2:y={y}:enable='{when}'")

    parts.append("[hook][build][end]concat=n=3:v=1:a=0," + ",".join([
        caption("brand.txt", 31, accent, 500),
        caption("hook.txt", min(56, max(1, 1400 // max(1, len(args.hook)))), "white", 550, f"lt(t,{title_time})"),
        caption("end.txt", min(60, 1400 // max(1, len(args.name))), "white", 550, f"gte(t,{title_time})"),
    ]) + "[v]")
    with tempfile.TemporaryDirectory() as work:
        for file, value in [("brand.txt", "FILAMENTO GREY MATTER"),
                            ("hook.txt", args.hook), ("end.txt", args.name)]:
            (Path(work) / file).write_text(value, encoding="utf-8")
        subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-n", *inputs,
                        "-filter_complex", ";".join(parts), "-map", "[v]", "-map", "1:a:0",
                        "-af", f"afade=t=out:st={length-1}:d=1", "-t", str(length), "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-movflags", "+faststart", output], cwd=work, check=True)
    print(output)


if __name__ == "__main__":
    main()
