import { useEffect, useRef, useState } from 'react';
import { FFmpeg } from '@ffmpeg/ffmpeg';
import { fetchFile, toBlobURL } from '@ffmpeg/util';

export default function VideoEditor() {
  const ffmpegRef = useRef<FFmpeg | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [music, setMusic] = useState<File | null>(null);
  const [musicVolume, setMusicVolume] = useState(35);
  const [previewUrl, setPreviewUrl] = useState('');
  const [duration, setDuration] = useState(0);
  const [start, setStart] = useState(0);
  const [end, setEnd] = useState(0);
  const [mute, setMute] = useState(false);
  const [width, setWidth] = useState('original');
  const [filter, setFilter] = useState('none');
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [message, setMessage] = useState('Choose a video to start editing. Your file stays in this browser.');

  useEffect(() => () => { if (previewUrl) URL.revokeObjectURL(previewUrl); }, [previewUrl]);

  function chooseVideo(selected?: File) {
    if (!selected) return;
    if (!selected.type.startsWith('video/')) { setMessage('Please choose a valid video file.'); return; }
    setFile(selected); setPreviewUrl(URL.createObjectURL(selected)); setStart(0); setEnd(0); setDuration(0);
    setMessage('Video loaded. Set your trim points and export.');
  }

  function chooseMusic(selected?: File) {
    if (!selected) return;
    if (!selected.type.startsWith('audio/')) { setMessage('Please choose a valid audio file.'); return; }
    setMusic(selected);
    setMute(false);
    setMessage('Background music selected. It will replace the video audio during export.');
  }

  async function loadEngine() {
    if (ffmpegRef.current?.loaded) return ffmpegRef.current;
    setMessage('Loading the free FFmpeg engine (first load may take a little time)…');
    const engine = new FFmpeg();
    engine.on('progress', ({ progress: value }) => setProgress(Math.max(0, Math.min(100, Math.round(value * 100)))));
    await engine.load({
      coreURL: await toBlobURL('https://unpkg.com/@ffmpeg/core@0.12.10/dist/umd/ffmpeg-core.js', 'text/javascript'),
      wasmURL: await toBlobURL('https://unpkg.com/@ffmpeg/core@0.12.10/dist/umd/ffmpeg-core.wasm', 'application/wasm')
    });
    ffmpegRef.current = engine;
    return engine;
  }

  async function exportVideo() {
    if (!file || loading) return;
    setLoading(true); setProgress(0);
    try {
      const engine = await loadEngine();
      const ext = (file.name.split('.').pop() || 'mp4').toLowerCase().replace(/[^a-z0-9]/g, '');
      const input = 'source.' + ext;
      const output = 'prakash-edited.mp4';
      const audioExt = (music?.name.split('.').pop() || 'mp3').toLowerCase().replace(/[^a-z0-9]/g, '');
      const audioInput = 'background.' + audioExt;
      try { await engine.deleteFile(input); } catch { /* no previous input file */ }
      try { await engine.deleteFile(output); } catch { /* no previous output file */ }
      try { await engine.deleteFile(audioInput); } catch { /* no previous audio file */ }
      await engine.writeFile(input, await fetchFile(file));
      const args = ['-i', input];
      if (music) {
        await engine.writeFile(audioInput, await fetchFile(music));
        args.push('-stream_loop', '-1', '-i', audioInput);
      }
      if (end > start && end > 0) args.push('-ss', String(start), '-t', String(end - start));
      if (music) {
        args.push('-map', '0:v:0', '-map', '1:a:0', '-af', 'volume=' + (musicVolume / 100), '-shortest');
      } else if (mute) {
        args.push('-an');
      }
      const videoFilters: string[] = [];
      if (width !== 'original') videoFilters.push('scale=' + width + ':-2');
      if (filter === 'warm') videoFilters.push('colorbalance=rs=0.08:gs=0.02:bs=-0.06');
      if (filter === 'cool') videoFilters.push('colorbalance=rs=-0.05:gs=0.01:bs=0.08');
      if (filter === 'vivid') videoFilters.push('eq=saturation=1.35:contrast=1.08');
      if (filter === 'mono') videoFilters.push('hue=s=0');
      if (filter === 'soft') videoFilters.push('eq=brightness=0.04:saturation=0.85');
      if (videoFilters.length) args.push('-vf', videoFilters.join(','));
      args.push('-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '23');
      if (!mute || music) args.push('-c:a', 'aac');
      args.push(output);
      await engine.exec(args);
      const data = await engine.readFile(output);
      const bytes = data instanceof Uint8Array ? data : new TextEncoder().encode(data);
      const url = URL.createObjectURL(new Blob([bytes.buffer as ArrayBuffer], { type: 'video/mp4' }));
      const link = document.createElement('a'); link.href = url; link.download = output; link.click();
      URL.revokeObjectURL(url);
      await engine.deleteFile(input); await engine.deleteFile(output);
      if (music) await engine.deleteFile(audioInput);
      setMessage('Export complete. Your edited MP4 has been downloaded.');
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Video export failed. Try a smaller video or another browser.');
    } finally { setLoading(false); }
  }

  return <section className="video-editor panel" id="video-editor">
    <div className="section-head"><div><span className="eyebrow">FREE CREATOR STUDIO</span><h2>Video Editor</h2><p className="muted">Trim · Music · Filters · Mute · Resize · MP4 export</p></div><span className="free-pill">FREE · OPEN SOURCE</span></div>
    <label className="video-upload"><input type="file" accept="video/*" onChange={e => chooseVideo(e.target.files?.[0])}/><span>＋ Choose video</span><small>MP4, MOV, WebM and browser-supported formats</small></label>
    {previewUrl && <div className="video-preview"><video src={previewUrl} controls onLoadedMetadata={e => { const d = e.currentTarget.duration; setDuration(d); setEnd(d); }}/></div>}
    {file && <>
      <label className="video-upload music-upload"><input type="file" accept="audio/*" onChange={e => chooseMusic(e.target.files?.[0])}/><span>♫ {music ? 'Change background music' : '＋ Add background music'}</span><small>{music ? music.name + ' · replaces the video's original audio' : 'Choose an MP3, WAV, AAC or other browser-supported audio file'}</small></label>
      {music && <div className="editor-field music-volume"><label>Background music volume: {musicVolume}%</label><input type="range" min="0" max="100" value={musicVolume} onChange={e=>setMusicVolume(Number(e.target.value))}/><button type="button" className="clear-tasks" onClick={()=>setMusic(null)}>Remove music</button></div>}
      <div className="editor-controls">
        <div className="editor-field"><label>Trim start (seconds)</label><input type="number" min="0" max={duration || undefined} step="0.1" value={start} onChange={e=>setStart(Math.max(0, Number(e.target.value)))}/></div>
        <div className="editor-field"><label>Trim end (seconds)</label><input type="number" min="0" max={duration || undefined} step="0.1" value={end} onChange={e=>setEnd(Math.max(0, Number(e.target.value)))}/></div>
        <div className="editor-field"><label>Output size</label><select value={width} onChange={e=>setWidth(e.target.value)}><option value="original">Original size</option><option value="1920">1080p width</option><option value="1280">720p width</option><option value="854">480p width</option></select></div>
        <div className="editor-field"><label>Video filter</label><select value={filter} onChange={e=>setFilter(e.target.value)}><option value="none">Original</option><option value="warm">Warm</option><option value="cool">Cool</option><option value="vivid">Vivid</option><option value="mono">Black &amp; white</option><option value="soft">Soft light</option></select></div>
        {!music && <label className="mute-toggle"><input type="checkbox" checked={mute} onChange={e=>setMute(e.target.checked)}/> Remove audio</label>}
        <button className="export-button" disabled={loading || (end > 0 && end <= start)} onClick={exportVideo}>{loading ? 'Processing…' : 'Export edited MP4 ↓'}</button>
      </div>
    </>}
    {loading && <div className="progress-track"><span style={{width: progress + '%'}}/></div>}
    <p className="editor-message" role="status">{message}</p>
    <p className="editor-note">Editing runs locally in your browser using FFmpeg WebAssembly. Background music replaces the source audio and loops to the video length. Color filters include warm, cool, vivid, monochrome and soft light. The engine downloads from a public CDN on first export. Large videos need more device memory and processing time.</p>
  </section>;
}
