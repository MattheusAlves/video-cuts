from pathlib import Path
import subprocess as sp, wave, math, json
root=Path.cwd()
work=root/'shadow-voice-build'
ff=next(root.glob('filmanto-grey-matter/.render-tools/imageio_ffmpeg/binaries/ffmpeg*.exe'))
piper=work/'piper/piper.exe'
source=root/'The Missing Shadow.mp4'
out=root/'The Missing Shadow - AI Narrator.mp4'
scenes=[
["How do you measure a planet when all you can see is a patch of ground?", "For Eratosthenes, the first clue came from a well in Egypt."],
["Picture the town of Syene at noon on the longest day of the year.", "Sunlight reached the water deep in a well. The sun was almost straight overhead."],
["But up north in Alexandria, an upright stick still cast a shadow.", "From that little shadow, he worked out the sun's angle. About seven point two degrees."],
["So why the difference? The sunlight comes in along nearly parallel lines.", "Follow each city's vertical down to Earth's center. There's the same angle again."],
["Seven point two degrees is one fiftieth of a circle.", "And the two cities were about five thousand stadia apart, in the units of the time."],
["Fifty stretches like that would take you all the way around Earth.", "Two hundred and fifty thousand stadia. All from the shadow of a stick."]]
def run(args,**kw):
 return sp.run(args,check=True,cwd=work,**kw)
lines=sum(scenes,[])
jobs=[dict(text=line,output_file=str(work/f'v{i}.wav')) for i,line in enumerate(lines)]
run([piper,'--model',work/'voice.onnx','--json-input','--length_scale','1.02','--sentence_silence','0.18'],input=''.join(json.dumps(j)+'\n' for j in jobs).encode())
starts=[0,10.6,24.3,36.1,48.6,59.3,74.3]
for i,scene in enumerate(scenes):
 data=[]; boundaries=[]
 for j,_ in enumerate(scene):
  with wave.open(str(work/f'v{i*2+j}.wav'),'rb') as f:
   rate=f.getframerate(); assert f.getsampwidth()==2 and f.getnchannels()==1
   if j==0:data.append(bytes(round(.16*rate)*2))
   data.append(f.readframes(f.getnframes()))
   data.append(bytes(round((.24 if j==0 else .42)*rate)*2))
   boundaries.append(sum(map(len,data))/(2*rate))
 duration=math.ceil(boundaries[-1]*20)/20
 with wave.open(str(work/f's{i}.wav'),'wb') as f:
  f.setparams((1,2,rate,0,'NONE',''))
  f.writeframes(b''.join(data).ljust(round(duration*rate)*2,b'\0'))
 filters=[f'setpts={duration/(starts[i+1]-starts[i]):.9f}*(PTS-STARTPTS)','fps=20','tpad=stop_mode=clone:stop_duration=0.2','drawbox=x=0:y=474:w=iw:h=62:color=0x10252a:t=fill']
 for j,line in enumerate(scene):
  fn=f'cap{i}-{j}.txt';(work/fn).write_text(line,encoding='utf8')
  cond=f"lt(t,{boundaries[0]:.5f})" if j==0 else f"gte(t,{boundaries[0]:.5f})"
  filters.append(f"drawtext=fontfile='C\\:/Windows/Fonts/segoeui.ttf':textfile={fn}:fontsize=21:fontcolor=0xfff0d8:x=(w-tw)/2:y=491:enable='{cond}'")
 run([ff,'-loglevel','error','-y','-ss',str(starts[i]),'-t',str(round(starts[i+1]-starts[i],3)),'-i',source,'-an','-vf',','.join(filters),'-t',str(duration),'-c:v','libx264','-crf','17','-preset','veryfast','-pix_fmt','yuv420p',f's{i}.mp4'])
(work/'list.txt').write_text(''.join(f"file s{i}.mp4\n" for i in range(6)))
with wave.open(str(work/'story.wav'),'wb') as w:
 for i in range(6):
  with wave.open(str(work/f's{i}.wav'),'rb') as f:
   if i==0:w.setparams(f.getparams())
   w.writeframes(f.readframes(f.getnframes()))
run([ff,'-loglevel','error','-y','-f','concat','-safe','0','-i','list.txt','-i','story.wav','-map','0:v','-map','1:a','-c:v','copy','-af','pan=stereo|c0=c0|c1=c0,loudnorm=I=-16:TP=-1.5:LRA=9','-ar','48000','-c:a','aac','-b:a','192k','-metadata:s:a:0','language=eng','-movflags','+faststart',out])
