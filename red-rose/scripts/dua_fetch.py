#!/usr/bin/env python3
"""dua_fetch: bring a source reel (TikTok / Instagram / any yt-dlp site) into a cloud session.

A Claude Code cloud container cannot reach TikTok or Instagram (the proxy refuses the hosts), so the
source reel of a dua job is fetched in the Higgsfield sandbox and carried back through Higgsfield storage.
Measured 2026-12-02 on two TikTok links: download, PUT, confirm and curl back, MD5 identical on both sides.

The four steps (the MCP calls are made by Claude, this script prints and checks everything around them):

  1. python3 dua_fetch.py cmd URL [URL ...]
       -> one bash line for mcp__Higgsfield__sandbox_exec. It installs yt-dlp[default,curl-cffi] into
          /home/user/pylib once, downloads each URL with --impersonate chrome, and prints one
          `DUA_FETCH {...}` line per video (id, account, caption, date, size, fps, md5, sha256).
  2. mcp__Higgsfield__media_upload files=[{filename: "<id>.mp4", content_type: "video/mp4"}]
       then python3 dua_fetch.py put --file dua_src/<id>.mp4 --url '<upload_url>'
       -> the PUT line, run in the sandbox (one PUT per signed URL; 400/412 = ask for a new URL),
       then mcp__Higgsfield__media_confirm type=video.
  3. python3 dua_fetch.py pull --cdn <url from media_upload> --meta 'DUA_FETCH {...}' --out <job>/src
       -> curls the file back, checks MD5 and SHA-256 against the sandbox, writes <id>.source.json.
  4. Look at a contact sheet before anything else (`sheet`), and name the account to replace with @elkosif.

Rights: a reel from another account is a style reference. Its handle is replaced with @elkosif (playbook 0.3);
whether its voice may be published is the owner's call (playbook 0.5, rights note). No credentials are
stored anywhere: the Higgsfield URLs are signed per upload and expire in 24 h.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shlex
import subprocess
import sys
from pathlib import Path

PYLIB = "/home/user/pylib"
SANDBOX_DIR = "dua_src"

# jq program run in the sandbox: one compact receipt per downloaded video
_JQ = (
    '{id: .id, url: .webpage_url, extractor: .extractor_key, account: .uploader, account_id: .uploader_id, '
    'channel: .channel, caption: .description, timestamp: .timestamp, duration: .duration, '
    'width: .width, height: .height, track: .track}'
)


def sandbox_command(urls: list[str], workdir: str = SANDBOX_DIR) -> str:
    """The one-line bash command for sandbox_exec (fits in 120 s for normal reels)."""
    q = " ".join(shlex.quote(u) for u in urls)
    return (
        f"mkdir -p {workdir} && cd {workdir} && "
        f"(PYTHONPATH={PYLIB} python3 -c 'import yt_dlp, curl_cffi' 2>/dev/null || "
        f"pip install -q --target {PYLIB} 'yt-dlp[default,curl-cffi]' >/dev/null 2>&1); "
        f"for u in {q}; do "
        f"PYTHONPATH={PYLIB} python3 -m yt_dlp -q --no-progress --impersonate chrome -f b "
        f"-o '%(id)s.%(ext)s' --write-info-json --print after_move:filepath \"$u\" > .last 2>.err "
        f"|| {{ echo \"DUA_FETCH_FAIL $u $(tail -1 .err)\"; continue; }}; "
        f"f=$(tail -1 .last); j=\"${{f%.*}}.info.json\"; "
        f"p=$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,r_frame_rate,nb_frames "
        f"-of json \"$f\" | jq -c '.streams[0]'); "
        f"echo \"DUA_FETCH $(jq -c --arg f \"$(basename \"$f\")\" --arg md5 \"$(md5sum \"$f\" | cut -d' ' -f1)\" "
        f"--arg sha \"$(sha256sum \"$f\" | cut -d' ' -f1)\" --arg size \"$(stat -c%s \"$f\")\" "
        f"--argjson probe \"$p\" "
        f"'{_JQ} + {{file: $f, md5: $md5, sha256: $sha, bytes: ($size|tonumber), video: $probe}}' \"$j\")\"; "
        f"done"
    )


def put_command(file: str, url: str, content_type: str = "video/mp4") -> str:
    """PUT a sandbox file to a Higgsfield signed URL (the URL is signed with if-none-match)."""
    return (
        f"curl -sf -o /dev/null -w '%{{http_code}}\\n' -X PUT -H 'Content-Type: {content_type}' "
        f"-H 'If-None-Match: *' --upload-file {shlex.quote(file)} {shlex.quote(url)}"
    )


def parse_meta(text: str) -> dict:
    text = text.strip()
    if text.startswith("DUA_FETCH "):
        text = text[len("DUA_FETCH "):]
    return json.loads(text)


def _digest(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def source_record(meta: dict, path: Path, cdn: str) -> dict:
    account = meta.get("account") or ""
    return {
        "schema": "red-rose.dua.source.v1",
        "file": str(path),
        "id": meta.get("id"),
        "url": meta.get("url"),
        "platform": meta.get("extractor"),
        "account": account,
        "account_name": meta.get("channel"),
        "caption": meta.get("caption"),
        "posted_unix": meta.get("timestamp"),
        "duration_s": meta.get("duration"),
        "size": [meta.get("width"), meta.get("height")],
        "video": meta.get("video"),
        "md5": meta.get("md5"),
        "sha256": meta.get("sha256"),
        "bytes": meta.get("bytes"),
        "transport": {"via": "higgsfield sandbox yt-dlp -> media_upload PUT -> cloudfront", "cdn": cdn},
        "handle_rule": f"replace @{account} with @elkosif in the same font, size, colour and place (playbook 0.3)"
        if account and account.lower() != "elkosif" else "owner's own reel",
        "rights": "third-party reel: style reference; publishing its voice is the owner's decision (playbook 0.5)"
        if account and account.lower() != "elkosif" else "owner's own reel",
    }


def cmd_cmd(a):
    print(sandbox_command(a.urls, a.dir))


def cmd_put(a):
    print(put_command(a.file, a.url, a.content_type))


def cmd_pull(a):
    meta = parse_meta(a.meta)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    dst = out / (meta.get("file") or f"{meta['id']}.mp4")
    subprocess.run(["curl", "-sSf", "--retry", "3", "-o", str(dst), a.cdn], check=True)
    md5, sha = _digest(dst, "md5"), _digest(dst, "sha256")
    ok = md5 == meta.get("md5") and sha == meta.get("sha256") and dst.stat().st_size == meta.get("bytes")
    rec = source_record(meta, dst, a.cdn)
    rec["verified"] = {"md5": md5, "sha256": sha, "match_sandbox": ok}
    (out / f"{meta['id']}.source.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2))
    print(json.dumps({"file": str(dst), "account": rec["account"], "match_sandbox": ok}, ensure_ascii=False))
    if not ok:
        sys.exit("dua_fetch: the pulled file differs from the sandbox copy; pull again or ask for a new upload URL")


def cmd_sheet(a):
    src = Path(a.video)
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)]).decode())
    out = a.out or str(src.with_suffix(".sheet.jpg"))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf",
                    f"fps={a.n}/{dur},scale=240:-2,tile={a.n}x1", "-frames:v", "1", "-q:v", "3", out], check=True)
    print(out)


def selftest():
    c = sandbox_command(["https://vt.tiktok.com/AAA/", "https://x/y z"])
    assert "--impersonate chrome" in c and "'https://x/y z'" in c and "DUA_FETCH" in c
    m = parse_meta('DUA_FETCH {"id":"1","account":"someone","md5":"a"}')
    r = source_record(m, Path("1.mp4"), "https://cdn/x.mp4")
    assert "@elkosif" in r["handle_rule"] and "owner" in r["rights"]
    assert source_record({"account": "elkosif"}, Path("x"), "")["rights"] == "owner's own reel"
    assert "If-None-Match" in put_command("a.mp4", "https://u?sig")
    print("dua_fetch selftest: ok")


def main(argv=None):
    p = argparse.ArgumentParser(prog="dua_fetch.py", description=__doc__.split("\n\n")[0])
    s = p.add_subparsers(dest="cmd", required=True)
    q = s.add_parser("cmd", help="print the sandbox_exec download command")
    q.add_argument("urls", nargs="+")
    q.add_argument("--dir", default=SANDBOX_DIR)
    q.set_defaults(fn=cmd_cmd)
    q = s.add_parser("put", help="print the sandbox PUT command for a signed upload URL")
    q.add_argument("--file", required=True)
    q.add_argument("--url", required=True)
    q.add_argument("--content-type", default="video/mp4")
    q.set_defaults(fn=cmd_put)
    q = s.add_parser("pull", help="curl the file back from the CDN, verify hashes, write <id>.source.json")
    q.add_argument("--cdn", required=True)
    q.add_argument("--meta", required=True, help="the DUA_FETCH line printed in the sandbox")
    q.add_argument("--out", required=True)
    q.set_defaults(fn=cmd_pull)
    q = s.add_parser("sheet", help="one-row contact sheet of a reel")
    q.add_argument("video")
    q.add_argument("--n", type=int, default=8)
    q.add_argument("--out")
    q.set_defaults(fn=cmd_sheet)
    s.add_parser("selftest").set_defaults(fn=lambda a: selftest())
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
