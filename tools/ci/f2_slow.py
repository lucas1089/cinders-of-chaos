"""Extract the F2 diagonal shots from the full recording, keeping all frames."""
import re, sys, subprocess
from pathlib import Path
root, server = Path(sys.argv[1]), Path(sys.argv[2]).read_text(errors="replace")
counts = {268:4,284:3,304:4,365:3}
for video in sorted(root.glob('new-*.mp4')):
    log=(root/('client-log-'+video.stem+'.txt')).read_text()
    length=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(video)]))
    times=[(int(s),int(ms)/1000) for s,ms in re.findall(r'spelltour: attempt (\d+) at (\d+) ms',log) if s!='248']
    scenes=re.findall(r'spelltour: F2 scene (\d+) (\w+) targets (\d+)',log)
    if not times or [x[0] for x in times]!=[int(x[0]) for x in scenes]:
        raise ValueError(video.name+' incomplete scenes')
    # !film starts three seconds before each cast. Keep a two second lead.
    offset=times[0][1]-(8.2 if 'beastmaster' in video.name else 5.5)
    with (root/'spells-report.txt').open('a') as out:
        for (sid,t),(_,direction,n) in zip(times,scenes):
            if int(n)!=counts.get(sid,1): raise ValueError('wrong number of targets')
            hit='-'
            if sid in counts:
                take=['NE','NO','SO','SE'].index(direction)+1
                m=re.search(r'\[F2 hits\] %s %s (\d+)'%(sid,take),server)
                hit=m[1] if m else 'unknown'
            start=max(0,t-offset-2.0)
            if start+4>length: raise ValueError('late cast')
            dest=root/f'f2-{sid}-{direction}-025x.mp4'
            subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-y','-ss',f'{start:.3f}','-t','6','-i',str(video),'-an','-vf','setpts=4*(PTS-STARTPTS),fps=30','-c:v','libx264','-preset','veryfast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)],check=True)
            print(f'{dest.name} source={video.name} start={start:.3f} targets={n} damaged={hit}',file=out)
