"""Manual private-repository TikTok intake; preserve source audio and video."""
import argparse, hashlib, json, os, re, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit


def validate_url(value):
    if not isinstance(value, str) or len(value) > 2048 or any(c.isspace() or ord(c)<32 for c in value):
        raise ValueError('Invalid URL')
    u = urlsplit(value)
    if u.scheme != 'https' or u.hostname not in {'www.tiktok.com','tiktok.com','vt.tiktok.com','vm.tiktok.com'} or u.username or u.password or u.port is not None or u.fragment:
        raise ValueError('Only direct HTTPS TikTok video links are accepted')
    pattern = r'/[A-Za-z0-9]+/?' if u.hostname in {'vt.tiktok.com','vm.tiktok.com'} else r'/@[A-Za-z0-9_.-]+/video/[0-9]+/?'
    if not re.fullmatch(pattern,u.path):
        raise ValueError('Expected one video, not a profile or playlist')
    return value


def verify(path):
    if not path.is_file() or path.stat().st_size > 250*1024*1024:
        raise ValueError('Missing or oversized source file')
    meta = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,codec_name,width,height:format=duration,format_name','-of','json',str(path)],timeout=30))
    streams = meta['streams']; v = next(s for s in streams if s['codec_type']=='video'); a = next(s for s in streams if s['codec_type']=='audio')
    duration = float(meta['format']['duration'])
    if not 0 < duration <= 600 or 'mp4' not in meta['format']['format_name'].split(',') or a['codec_name']!='aac':
        raise ValueError('Expected MP4 with AAC audio and duration <= 600 seconds; no transcoding of source')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(path),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True,timeout=180)
    with path.open('rb') as f: sha=hashlib.file_digest(f,'sha256').hexdigest()
    return {'schema':'dua-inbox.v1','sha256':sha,'bytes':path.stat().st_size,'width':v['width'],'height':v['height'],'video_codec':v['codec_name'],'audio_codec':a['codec_name'],'duration_seconds':duration,'full_decode':'passed','source_transcoded':False}


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    if os.environ.get('DUA_REPO_PRIVATE') != 'true' or os.environ.get('DUA_RIGHTS_CONFIRMED') != 'true':
        raise SystemExit('Private repository and rights confirmation required')
    url=validate_url(os.environ.get('DUA_VIDEO_URL',''))
    a.out.mkdir(parents=True,exist_ok=False)
    subprocess.run([sys.executable,'-m','yt_dlp','--ignore-config','--no-playlist','--no-overwrites','--socket-timeout','20','--retries','2','--extractor-retries','2','--max-filesize','250M','--match-filter','duration <= 600','-f','bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]','--merge-output-format','mp4','-o',str(a.out/'SRC.%(ext)s'),'--',url],check=True,timeout=300)
    receipt=verify(a.out/'SRC.mp4')
    (a.out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8')
    print(json.dumps(receipt))


if __name__=='__main__':main()
