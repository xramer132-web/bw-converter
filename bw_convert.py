import argparse
import subprocess
from pathlib import Path

def ffmpeg_decode_to_s16le(inp: Path, rate: int) -> bytes:
    # Decode any audio ffmpeg supports -> mono, 16-bit signed little-endian PCM to stdout
    cmd = [
        "ffmpeg",
        "-hide_banner", "-loglevel", "error",
        "-i", str(inp),
        "-vn",
        "-ac", "1",
        "-ar", str(rate),
        "-f", "s16le",
        "pipe:1",
    ]
    try:
        return subprocess.check_output(cmd)
    except FileNotFoundError:
        raise SystemExit("FFmpeg not found. Make sure 'ffmpeg -version' works in THIS terminal.")
    except subprocess.CalledProcessError:
        raise SystemExit("FFmpeg failed to decode this file. Try a different mp3 or check the file path.")

def s16le_bytes_to_u8(raw: bytes, volume: float) -> bytearray:
    if len(raw) < 2:
        return bytearray()
    if len(raw) % 2 != 0:
        raw = raw[:-1]

    out = bytearray(len(raw) // 2)

    for i in range(0, len(raw), 2):
        s = int.from_bytes(raw[i:i+2], "little", signed=True)  # -32768..32767

        # volume
        s = int(s * volume)
        if s > 32767: s = 32767
        if s < -32768: s = -32768

        # map to 0..255 (Binary Waterfall style)
        out[i // 2] = ((s + 32768) >> 8) & 0xFF

    return out

def main():
    ap = argparse.ArgumentParser(description="Convert MP3 -> Binary Waterfall .txt (raw 8-bit bytes).")
    ap.add_argument("input", help="Input audio file (mp3/wav/etc)")
    ap.add_argument("output", help="Output .txt (raw bytes)")
    ap.add_argument("--rate", type=int, default=44100, help="Sample rate (default 44100). Try 22050 if wrong speed.")
    ap.add_argument("--volume", type=float, default=1.0, help="Volume multiplier (default 1.0). Try 0.7 if harsh.")
    ap.add_argument("--seconds", type=float, default=0.0, help="Export only first N seconds for testing (optional).")
    args = ap.parse_args()

    inp = Path(args.input)
    outp = Path(args.output)

    if not inp.exists():
        raise SystemExit(f"Input not found: {inp}")

    # Optional trim: let ffmpeg do it
    if args.seconds and args.seconds > 0:
        cmd = [
            "ffmpeg",
            "-hide_banner", "-loglevel", "error",
            "-t", str(args.seconds),
            "-i", str(inp),
            "-vn",
            "-ac", "1",
            "-ar", str(args.rate),
            "-f", "s16le",
            "pipe:1",
        ]
        try:
            raw = subprocess.check_output(cmd)
        except Exception:
            raise SystemExit("FFmpeg trim/decode failed (check file path).")
    else:
        raw = ffmpeg_decode_to_s16le(inp, args.rate)

    bw = s16le_bytes_to_u8(raw, args.volume)
    if not bw:
        raise SystemExit("No audio produced. File may be empty/unsupported.")

    outp.parent.mkdir(parents=True, exist_ok=True)
    with open(outp, "wb") as f:
        f.write(bw)

    print(f"✅ Wrote {len(bw)} bytes to: {outp}")
    print("If playback is too fast/slow: rerun with --rate 22050 or --rate 11025")

if __name__ == "__main__":
    main()