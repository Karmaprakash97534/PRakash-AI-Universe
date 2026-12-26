import { useEffect, useRef, useState } from 'react';
import { FFmpeg } from '@ffmpeg/ffmpeg';
import { fetchFile, toBlobURL } from '@ffmpeg/util';

export default function VideoEditor() {
  const ffmpegRef = useRef<FFmpeg | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [music, setMusic] = useState<File | null>(null);
  const [additionalClips, setAdditionalClips] = useState<File[]>([]);
  const [musicVolume, setMusicVolume] = useState(35);
  const [previewUrl, setPreviewUrl] = useState('');
  const [duration, setDuration] = useState(0);
  const [start, setStart] = useState(0);
  const [end, setEnd] = useState(0);
  const [mute, setMute] = useState(false);
  const [width, setWidth] = useState('original');
  const [filter, setFilter] = useState('none');
  const [titleText, setTitleText] = useState('');
  const [titlePosition, setTitlePosition] = useState('bottom');
  const [titleColor, setTitleColor] = useState('#ffffff');
  const [subtitles, setSubtitles] = useState<Array<{id:number;text:string;start:number;end:number;position:string;color:string}>>([]);
  const [nextSubtitleId, setNextSubtitleId] = useState(1);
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

  function chooseAdditionalClips(selected: FileList | null) {
    if (!selected?.length) return;
    const incoming = Array.from(selected).filter(item => item.type.startsWith('video/'));
    if (incoming.length !== selected.length) setMessage('Some files were skipped because they are not videos.');
    setAdditionalClips(current => [...current, ...incoming].slice(0, 5));
  }

  function chooseMusic(selected?: File) {
    if (!selected) return;
    if (!selected.type.startsWith('audio/')) { setMessage('Please choose a valid audio file.'); return; }
    setMusic(selected);
    setMute(false);
    setMessage('Background music selected. It will replace the video audio during export.');
  }

  async function createTitleOverlay() {
    const canvas = document.createElement('canvas');
    canvas.width = 1280; canvas.height = 720;
    const context = canvas.getContext('2d');
    if (!context) throw new Error('Could not create the title overlay.');
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.font = 'bold 54px Arial';
    context.textAlign = 'center';
    context.textBaseline = 'middle';
    const words = titleText.trim().split(/\\s+/);
    const lines: string[] = [];
    let line = '';
    for (const word of words) {
      const candidate = line ? line + ' ' + word : word;
      if (context.measureText(candidate).width > 1100 && line) { lines.push(line); line = word; }
      else line = candidate;
    }
    if (line) lines.push(line);
    const lineHeight = 66;
    const blockHeight = lines.length * lineHeight;
    const centerY = titlePosition === 'top' ? 90 + blockHeight / 2 : titlePosition === 'center' ? 360 : 630 - blockHeight / 2;
    context.lineWidth = 7;
    context.lineJoin = 'round';
    context.strokeStyle = 'rgba(0,0,0,0.82)';
    context.fillStyle = titleColor;
    lines.forEach((item, index) => {
      const y = centerY - blockHeight / 2 + lineHeight / 2 + index * lineHeight;
      context.strokeText(item, 640, y, 1120);
      context.fillText(item, 640, y, 1120);
    });
    const blob = await new Promise<Blob>((resolve, reject) => canvas.toBlob(value => value ? resolve(value) : reject(new Error('Could not render title image.')), 'image/png'));
    return fetchFile(blob);
  }

  async function createSubtitleOverlay(cue: {text:string;position:string;color:string}) {
    const canvas = document.createElement('canvas');
    canvas.width = 1280; canvas.height = 720;
    const context = canvas.getContext('2d');
    if (!context) throw new Error('Could not create a subtitle overlay.');
    context.font = 'bold 42px Arial';
    context.textAlign = 'center';
    context.textBaseline = 'middle';
    const words = cue.text.trim().split(/\\s+/);
    const lines: string[] = [];
    let line = '';
    for (const word of words) {
      const candidate = line ? line + ' ' + word : word;
      if (context.measureText(candidate).width > 1080 && line) { lines.push(line); line = word; }
      else line = candidate;
    }
    if (line) lines.push(line);
    const lineHeight = 52;
    const blockHeight = lines.length * lineHeight;
    const centerY = cue.position === 'top' ? 85 + blockHeight / 2 : cue.position === 'center' ? 360 : 635 - blockHeight / 2;
    const boxWidth = Math.min(1160, Math.max(...lines.map(item => context.measureText(item).width)) + 48);
    context.fillStyle = 'rgba(0,0,0,0.58)';
    context.fillRect((1280 - boxWidth) / 2, centerY - blockHeight / 2 - 12, boxWidth, blockHeight + 24);
    context.lineWidth = 3;
    context.strokeStyle = 'rgba(0,0,0,0.9)';
    context.fillStyle = cue.color;
    lines.forEach((item, index) => {
      const y = centerY - blockHeight / 2 + lineHeight / 2 + index * lineHeight;
      context.strokeText(item, 640, y, 1080);
      context.fillText(item, 640, y, 1080);
    });
    const blob = await new Promise<Blob>((resolve, reject) => canvas.toBlob(value => value ? resolve(value) : reject(new Error('Could not render subtitle image.')), 'image/png'));
    return fetchFile(blob);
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
      const titleInput = 'title-overlay.png';
      const hasTitle = titleText.trim().length > 0;
      const activeSubtitles = subtitles.filter(cue => cue.text.trim() && cue.end > cue.start && cue.start >= 0);
      try { await engine.deleteFile(input); } catch { /* no previous input file */ }
      try { await engine.deleteFile(output); } catch { /* no previous output file */ }
      try { await engine.deleteFile(audioInput); } catch { /* no previous audio file */ }
      try { await engine.deleteFile(titleInput); } catch { /* no previous title file */ }
      const videoFilters: string[] = [];
      if (width !== 'original') videoFilters.push('scale=' + width + ':-2');
      if (filter === 'warm') videoFilters.push('colorbalance=rs=0.08:gs=0.02:bs=-0.06');
      if (filter === 'cool') videoFilters.push('colorbalance=rs=-0.05:gs=0.01:bs=0.08');
      if (filter === 'vivid') videoFilters.push('eq=saturation=1.35:contrast=1.08');
      if (filter === 'mono') videoFilters.push('hue=s=0');
      if (filter === 'soft') videoFilters.push('eq=brightness=0.04:saturation=0.85');

      const args: string[] = [];
      const mergeMode = additionalClips.length > 0;
      if (mergeMode) {
        const allClips = [file, ...additionalClips];
        const labels: string[] = [];
        for (let i = 0; i < allClips.length; i++) {
          const clipExt = (allClips[i].name.split('.').pop() || 'mp4').toLowerCase().replace(/[^a-z0-9]/g, '');
          const clipInput = 'clip-' + i + '.' + clipExt;
          await engine.writeFile(clipInput, await fetchFile(allClips[i]));
          args.push('-i', clipInput);
          const filters = ['scale=1280:720:force_original_aspect_ratio=decrease', 'pad=1280:720:(ow-iw)/2:(oh-ih)/2', 'setsar=1', 'fps=30', ...videoFilters];
          labels.push('[' + i + ':v]' + filters.join(',') + '[v' + i + ']');
        }
        if (music) {
          await engine.writeFile(audioInput, await fetchFile(music));
          args.push('-stream_loop', '-1', '-i', audioInput);
        }
        let graph = labels.join(';') + ';' + allClips.map((_, i) => '[v' + i + ']').join('') + 'concat=n=' + allClips.length + ':v=1:a=0[vout]';
        let videoMap = '[vout]';
        let nextInputIndex = allClips.length + (music ? 1 : 0);
        if (hasTitle) {
          await engine.writeFile(titleInput, await createTitleOverlay());
          args.push('-i', titleInput);
          graph += ';[' + nextInputIndex + ':v][vout]scale2ref=w=iw:h=ih[title][base];[base][title]overlay=0:0[vtitle]';
          videoMap = '[vtitle]';
          nextInputIndex++;
        }
        for (let i = 0; i < activeSubtitles.length; i++) {
          const cue = activeSubtitles[i];
          const subtitleInput = 'subtitle-' + i + '.png';
          await engine.writeFile(subtitleInput, await createSubtitleOverlay(cue));
          args.push('-i', subtitleInput);
          const baseLabel = 'subbase' + i;
          const overlayLabel = 'subout' + i;
          graph += ';[' + nextInputIndex + ':v][' + videoMap.slice(1, -1) + ']scale2ref=w=iw:h=ih[subimg' + i + '][' + baseLabel + '];[' + baseLabel + '][subimg' + i + ']overlay=0:0:enable=\'between(t,' + cue.start + ',' + cue.end + ')\'[' + overlayLabel + ']';
          videoMap = '[' + overlayLabel + ']';
          nextInputIndex++;
        }
        args.push('-filter_complex', graph, '-map', videoMap);
        if (music) {
          args.push('-map', String(allClips.length) + ':a:0', '-af', 'volume=' + (musicVolume / 100), '-shortest');
        } else {
          args.push('-an');
        }
      } else {
        await engine.writeFile(input, await fetchFile(file));
        args.push('-i', input);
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
        if (hasTitle || activeSubtitles.length) {
          let graph = '[0:v]' + (videoFilters.length ? videoFilters.join(',') : 'null') + '[base]';
          let videoMap = '[base]';
          let nextInputIndex = music ? 2 : 1;
          if (hasTitle) {
            await engine.writeFile(titleInput, await createTitleOverlay());
            args.push('-i', titleInput);
            graph += ';[' + nextInputIndex + ':v][base]scale2ref=w=iw:h=ih[title][titlebase];[titlebase][title]overlay=0:0[vtitle]';
            videoMap = '[vtitle]';
            nextInputIndex++;
          }
          for (let i = 0; i < activeSubtitles.length; i++) {
            const cue = activeSubtitles[i];
            const subtitleInput = 'subtitle-' + i + '.png';
            await engine.writeFile(subtitleInput, await createSubtitleOverlay(cue));
            args.push('-i', subtitleInput);
            graph += ';[' + nextInputIndex + ':v][' + videoMap.slice(1, -1) + ']scale2ref=w=iw:h=ih[subimg' + i + '][subbase' + i + '];[subbase' + i + '][subimg' + i + ']overlay=0:0:enable=\'between(t,' + cue.start + ',' + cue.end + ')\'[subout' + i + ']';
            videoMap = '[subout' + i + ']';
            nextInputIndex++;
          }
          args.push('-filter_complex', graph, '-map', videoMap);
        } else if (videoFilters.length) args.push('-vf', videoFilters.join(','));
      }
      args.push('-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '23');
      if ((!mute && !mergeMode) || music) args.push('-c:a', 'aac');
      args.push(output);
      await engine.exec(args);
      const data = await engine.readFile(output);
      const bytes = data instanceof Uint8Array ? data : new TextEncoder().encode(data);
      const url = URL.createObjectURL(new Blob([bytes.buffer as ArrayBuffer], { type: 'video/mp4' }));
      const link = document.createElement('a'); link.href = url; link.download = output; link.click();
      URL.revokeObjectURL(url);
      if (!additionalClips.length) await engine.deleteFile(input);
      if (additionalClips.length) {
        for (let i = 0; i <= additionalClips.length; i++) {
          const clipExt = ([file, ...additionalClips][i].name.split('.').pop() || 'mp4').toLowerCase().replace(/[^a-z0-9]/g, '');
          try { await engine.deleteFile('clip-' + i + '.' + clipExt); } catch { /* already cleaned */ }
        }
      }
      await engine.deleteFile(output);
      if (music) await engine.deleteFile(audioInput);
      if (hasTitle) await engine.deleteFile(titleInput);
      for (let i = 0; i < activeSubtitles.length; i++) { try { await engine.deleteFile('subtitle-' + i + '.png'); } catch { /* already cleaned */ } }
      setMessage('Export complete. Your edited MP4 has been downloaded.');
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Video export failed. Try a smaller video or another browser.');
    } finally { setLoading(false); }
  }

  return <section className="video-editor panel" id="video-editor">
    <div className="section-head"><div><span className="eyebrow">FREE CREATOR STUDIO</span><h2>Video Editor</h2><p className="muted">Merge clips · Timed subtitles · Titles · Trim · Music · Filters · Mute · Resize · MP4 export</p></div><span className="free-pill">FREE · OPEN SOURCE</span></div>
    <label className="video-upload"><input type="file" accept="video/*" onChange={e => chooseVideo(e.target.files?.[0])}/><span>＋ Choose video</span><small>MP4, MOV, WebM and browser-supported formats</small></label>
    {file && <div className="editor-field clip-merge"><label>Add more clips (up to 5 additional videos)</label><input type="file" accept="video/*" multiple onChange={e => chooseAdditionalClips(e.target.files)}/><small>{additionalClips.length ? (additionalClips.length + ' additional clip(s) selected. Merge order: main video, then added clips.') : 'Select extra clips to merge them after the main video.'}</small>{additionalClips.length > 0 && <button type="button" className="clear-tasks" onClick={() => setAdditionalClips([])}>Clear extra clips</button>}</div>}
    {previewUrl && <div className="video-preview"><video src={previewUrl} controls onLoadedMetadata={e => { const d = e.currentTarget.duration; setDuration(d); setEnd(d); }}/></div>}
    {file && <>
      <label className="video-upload music-upload"><input type="file" accept="audio/*" onChange={e => chooseMusic(e.target.files?.[0])}/><span>♫ {music ? 'Change background music' : '＋ Add background music'}</span><small>{music ? music.name + ' · replaces original audio' : 'Choose an MP3, WAV, AAC or other browser-supported audio file'}</small></label>
      {music && <div className="editor-field music-volume"><label>Background music volume: {musicVolume}%</label><input type="range" min="0" max="100" value={musicVolume} onChange={e=>setMusicVolume(Number(e.target.value))}/><button type="button" className="clear-tasks" onClick={()=>setMusic(null)}>Remove music</button></div>}
      <div className="title-controls">
        <div className="editor-field"><label>Video title / caption</label><input type="text" maxLength={120} placeholder="Type a title or caption…" value={titleText} onChange={e => setTitleText(e.target.value)}/><small>Text is burned into the exported video.</small></div>
        <div className="editor-field"><label>Title position</label><select value={titlePosition} onChange={e => setTitlePosition(e.target.value)}><option value="top">Top</option><option value="center">Center</option><option value="bottom">Bottom</option></select></div>
        <div className="editor-field"><label>Title color</label><select value={titleColor} onChange={e => setTitleColor(e.target.value)}><option value="#ffffff">White</option><option value="#ffe066">Yellow</option><option value="#70e1d0">Mint</option><option value="#ff8a8a">Coral</option></select></div>
      </div>
      <div className="subtitle-panel">
        <div className="subtitle-heading"><div><b>Timed subtitles</b><small>Add captions that appear only during selected time ranges.</small></div><button type="button" className="clear-tasks" onClick={() => { setSubtitles(current => [...current, { id: nextSubtitleId, text: '', start: 0, end: Math.max(1, Math.min(duration || 5, 5)), position: 'bottom', color: '#ffffff' }]); setNextSubtitleId(current => current + 1); }}>＋ Add subtitle</button></div>
        {subtitles.map((cue, index) => <div className="subtitle-row" key={cue.id}>
          <div className="editor-field subtitle-text"><label>Subtitle {index + 1}</label><input maxLength={160} value={cue.text} placeholder="Enter subtitle text…" onChange={e => setSubtitles(current => current.map(item => item.id === cue.id ? { ...item, text: e.target.value } : item))}/></div>
          <div className="editor-field"><label>Start (sec)</label><input type="number" min="0" max={duration || undefined} step="0.1" value={cue.start} onChange={e => setSubtitles(current => current.map(item => item.id === cue.id ? { ...item, start: Math.max(0, Number(e.target.value)) } : item))}/></div>
          <div className="editor-field"><label>End (sec)</label><input type="number" min="0" max={duration || undefined} step="0.1" value={cue.end} onChange={e => setSubtitles(current => current.map(item => item.id === cue.id ? { ...item, end: Math.max(0, Number(e.target.value)) } : item))}/></div>
          <div className="editor-field"><label>Position</label><select value={cue.position} onChange={e => setSubtitles(current => current.map(item => item.id === cue.id ? { ...item, position: e.target.value } : item))}><option value="top">Top</option><option value="center">Center</option><option value="bottom">Bottom</option></select></div>
          <div className="editor-field"><label>Text color</label><select value={cue.color} onChange={e => setSubtitles(current => current.map(item => item.id === cue.id ? { ...item, color: e.target.value } : item))}><option value="#ffffff">White</option><option value="#ffe066">Yellow</option><option value="#70e1d0">Mint</option><option value="#ff8a8a">Coral</option></select></div>
          <button type="button" className="clear-tasks subtitle-remove" onClick={() => setSubtitles(current => current.filter(item => item.id !== cue.id))}>Remove</button>
          {cue.end <= cue.start && <small className="subtitle-warning">End time must be after start time.</small>}
        </div>)}
        <small className="subtitle-hint">Subtitles are burned into the MP4 export. Times are measured from the beginning of the exported video. When merging clips, use the combined timeline.</small>
      </div>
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
    <p className="editor-note">Editing runs locally in your browser using FFmpeg WebAssembly. When extra clips are selected, they are merged after the main video, normalized to 720p, and original clip audio is removed; add background music if required. Background music replaces the source audio and loops to the video length. Text titles and timed subtitles can be positioned at the top, center or bottom and are rendered into the exported video. Color filters include warm, cool, vivid, monochrome and soft light. The engine downloads from a public CDN on first export. Large videos need more device memory and processing time.</p>
  </section>;
}
