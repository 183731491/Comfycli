"""Verify a 60fps VFI output against its source (fps / frames / duration / audio / PTS continuity)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

GAP_MS_LIMIT = 25  # mkv 时间戳是毫秒精度，1/60=16.7ms 会抖成 16/17ms；>=25ms 才算真丢帧
# 时长容差：容器（mp4→mkv）与音轨长度差异通常在 1s 内，取绝对/相对两者较大值
DUR_TOL_ABS = 1.5
DUR_TOL_REL = 0.002


def probe(path: Path) -> dict:
    d = json.loads(
        subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames,channels",
                "-show_entries",
                "format=duration,size,format_name",
                "-of",
                "json",
                str(path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        ).stdout
    )
    vs = [s for s in d["streams"] if s["codec_type"] == "video" and (s.get("width") or 0) > 300]
    aus = [(s["codec_name"], s.get("channels")) for s in d["streams"] if s["codec_type"] == "audio"]
    v = vs[0]
    dur = float(d["format"]["duration"])
    num, den = (int(x) for x in str(v["r_frame_rate"]).split("/"))
    fps = num / den
    nbf = int(v["nb_frames"]) if str(v.get("nb_frames", "")).isdigit() else round(fps * dur)
    return {
        "res": f"{v['width']}x{v['height']}",
        "fps": fps,
        "fps_str": f"{num}/{den}",
        "frames": nbf,
        "dur": dur,
        "audio": aus,
        "fmt": (d["format"].get("format_name") or ""),
        "size": int(d["format"]["size"]),
    }


def pts_gaps(path: Path) -> tuple[int, int, float]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    ).stdout
    ts = sorted({round(float(x), 6) for x in out.split() if x.strip()})
    diffs = [round((b - a) * 1000) for a, b in zip(ts, ts[1:])]
    big = [d for d in diffs if d >= GAP_MS_LIMIT]
    return len(ts), len(big), (max(diffs) if diffs else 0)


def main() -> int:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    if not out.exists():
        print(f"FAIL {out.name}: 文件不存在")
        return 1
    s, o = probe(src), probe(out)
    ngap, nbig, maxgap = pts_gaps(out)
    ok = True
    print(f"== {out.name} ==")
    print(f"  源  : {s['res']} {s['fps_str']}fps {s['frames']}帧 {s['dur']:.1f}s audio={s['audio']}")
    print(f"  输出: {o['res']} {o['fps_str']}fps {o['frames']}帧 {o['dur']:.1f}s audio={o['audio']} {o['fmt']} {o['size'] / 2**30:.2f}GiB")

    def check(cond: bool, msg: str) -> None:
        nonlocal ok
        print(("  [OK]   " if cond else "  [FAIL] ") + msg)
        ok = ok and cond

    check(abs(o["fps"] - 60) < 0.01, f"帧率 = 60fps（实际 {o['fps']:.3f}）")
    check(o["res"] == s["res"], f"分辨率与源一致（{o['res']}）")
    tol = max(DUR_TOL_ABS, s["dur"] * DUR_TOL_REL)
    check(abs(o["dur"] - s["dur"]) <= tol, f"时长差 ≤{tol:.2f}s（{o['dur'] - s['dur']:+.2f}s）")
    # 输出内部一致性：帧数必须与自身时长吻合（±2 帧容差，mkv 毫秒取整会造成 1 帧误差）
    check(abs(o["frames"] - o["dur"] * 60) <= 2,
          f"帧数与输出时长自洽（{o['frames']} 帧 / {o['dur'] * 60:.1f} 期望）")
    # 覆盖面：输出时长换算回去应≈源时长（RIFE 在切镜处会跳帧，允许千分级偏差）
    check(abs(o["frames"] / 60 - s["dur"]) <= tol,
          f"帧数覆盖源时长（{o['frames'] / 60:.2f}s vs 源 {s['dur']:.2f}s，差 {o['frames'] / 60 - s['dur']:+.2f}s）")
    check(o["audio"] == s["audio"], f"音轨与源一致（{o['audio']}）")
    check(nbig == 0, f"PTS 无 >= {GAP_MS_LIMIT}ms 的空隙（最大间隔 {maxgap}ms，时间戳数 {ngap}）")
    print("  结论:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
