import sherpa_onnx, numpy as np, wave, sys, json
M='models/sherpa-onnx-whisper-small/'
r=sherpa_onnx.OfflineRecognizer.from_whisper(encoder=M+'small-encoder.int8.onnx',decoder=M+'small-decoder.int8.onnx',tokens=M+'small-tokens.txt',language='fr',task='transcribe',num_threads=4)
w=wave.open('song16k.wav'); a=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
t0,t1,win,hop=float(sys.argv[1]),float(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4])
out=[]
t=t0
while t<t1:
    s=r.create_stream(); s.accept_waveform(16000,a[int(t*16000):int((t+win)*16000)]); r.decode_stream(s)
    out.append((round(t,2),s.result.text.strip())); print(out[-1],flush=True); t+=hop
json.dump(out,open(sys.argv[5],'w'),ensure_ascii=False)
