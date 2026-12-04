#!/usr/bin/env python3
"""Maharat Al-Dua engine - one command line for the whole rebuild.

  python3 -I -X utf8 scripts/dua.py analyze SRC.mp4 WORK
  (read WORK/review/detect_sheet.jpg, fill text/role in WORK/elements.json)
  python3 -I -X utf8 scripts/dua.py build   WORK --fonts FONTS_ROOT
  python3 -I -X utf8 scripts/dua.py clips-scan  CATALOG.json DIR [DIR ...]
  python3 -I -X utf8 scripts/dua.py clips-pick  CATALOG.json WORK --used references/dua_used_clips.json [--prefer quran,incense]
  python3 -I -X utf8 scripts/dua.py clips-sheet WORK
  python3 -I -X utf8 scripts/dua.py render  WORK OUT.mp4
  python3 -I -X utf8 scripts/dua.py qa      WORK OUT.mp4
  python3 -I -X utf8 scripts/dua.py clips-commit WORK --used references/dua_used_clips.json   (after delivery)
  python3 -I -X utf8 scripts/dua.py bench   BENCH_DIR --fonts FONTS_ROOT [--seed 7]
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dua_engine import analyze, bench, build, clips, qa, render  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USED_DEFAULT = os.path.join(HERE, "references", "dua_used_clips.json")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze")
    a.add_argument("src")
    a.add_argument("work")
    a.add_argument("--max-obs", type=int, default=40)
    b = sub.add_parser("build")
    b.add_argument("work")
    b.add_argument("--fonts", required=False, help="fonts-library-v1 root (contains library_index.json and files/)")
    b.add_argument("--index", default=None)
    b.add_argument("--min-iou", type=float, default=0.90)
    b.add_argument("--handle", default="@elkosif")
    c = sub.add_parser("clips-scan")
    c.add_argument("catalog")
    c.add_argument("dirs", nargs="+")
    p = sub.add_parser("clips-pick")
    p.add_argument("catalog")
    p.add_argument("work")
    p.add_argument("--used", default=USED_DEFAULT)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--prefer", default=None)
    s = sub.add_parser("clips-sheet")
    s.add_argument("work")
    m = sub.add_parser("clips-commit")
    m.add_argument("work")
    m.add_argument("--used", default=USED_DEFAULT)
    r = sub.add_parser("render")
    r.add_argument("work")
    r.add_argument("out")
    r.add_argument("--crf", type=int, default=16)
    r.add_argument("--preset", default="slow")
    r.add_argument("--limit", type=int, default=None, help="render only the first N frames (preview)")
    q = sub.add_parser("qa")
    q.add_argument("work")
    q.add_argument("out")
    k = sub.add_parser("bench")
    k.add_argument("dir")
    k.add_argument("--fonts", required=True)
    k.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    if args.cmd == "analyze":
        analyze.analyse(args.src, args.work, max_obs=args.max_obs)
    elif args.cmd == "build":
        build.build(args.work, args.fonts, args.index, args.min_iou, args.handle)
    elif args.cmd == "clips-scan":
        clips.scan(args.dirs, args.catalog)
    elif args.cmd == "clips-pick":
        plan = clips.pick(args.catalog, os.path.join(args.work, "analysis.json"), args.used,
                          os.path.join(args.work, "clips_plan.json"), args.seed, args.prefer)
        for c in plan["clips"]:
            print(f"  shot {c['shot']}: {c['path']} @ {c['start']}s")
    elif args.cmd == "clips-sheet":
        clips.contact_sheet(os.path.join(args.work, "clips_plan.json"),
                            os.path.join(args.work, "review", "clips_sheet.jpg"))
    elif args.cmd == "clips-commit":
        used = clips.commit(os.path.join(args.work, "clips_plan.json"), args.used)
        print(f"used log: {len(used)} clips")
    elif args.cmd == "render":
        render.render(args.work, os.path.join(args.work, "clips_plan.json"), args.out, args.crf, args.preset, args.limit)
    elif args.cmd == "qa":
        ok, _ = qa.check(args.work, args.out)
        sys.exit(0 if ok else 1)
    elif args.cmd == "bench":
        bench.run(args.dir, args.fonts, args.seed)


if __name__ == "__main__":
    main()
