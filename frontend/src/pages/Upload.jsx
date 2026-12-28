import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Icon } from '../components/farm.jsx'
import { api } from '../services/api.js'
import { useLang } from '../i18n.jsx'

const EXT = { video: ['.mp4', '.avi', '.mov', '.mkv', '.webm'], audio: ['.wav', '.mp3', '.flac', '.ogg', '.m4a'] }
const LIMIT_MB = { video: 500, audio: 100 }

function Preview({ kind, file }) {
  const { t } = useLang()
  const url = useMemo(() => URL.createObjectURL(file), [file])
  const [bad, setBad] = useState(false)
  useEffect(() => { setBad(false); return () => URL.revokeObjectURL(url) }, [url])
  if (bad) return <p className="note">{t('no_preview')}</p>
  const Tag = kind
  return <Tag controls preload="metadata" src={url} onError={() => setBad(true)} />
}

function Pick({ kind, label, file, onFile, disabled }) {
  const { t } = useLang()
  const input = useRef(null)
  const [error, setError] = useState(null)
  const take = (f) => {
    if (!f || disabled) return
    const ext = f.name.slice(f.name.lastIndexOf('.')).toLowerCase()
    if (!EXT[kind].includes(ext)) return setError(`${t('err_type')} ${EXT[kind].join(', ')}`)
    if (f.size > LIMIT_MB[kind] * 1024 * 1024) return setError(`${t('err_size')} ${LIMIT_MB[kind]}`)
    if (!f.size) return setError(t('err_empty'))
    setError(null); onFile(f)
  }
  return (
    <section className="card pick" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); take(e.dataTransfer.files[0]) }}>
      <input ref={input} type="file" accept={EXT[kind].join(',')} hidden aria-label={label}
        onChange={(e) => { take(e.target.files[0]); e.target.value = '' }} />
      {file ? (
        <>
          <Preview kind={kind} file={file} />
          <p className="file"><Icon name="check" /> {file.name}</p>
          <button className="btn" disabled={disabled} onClick={() => onFile(null)}>{t('remove')}</button>
        </>
      ) : (
        <button className="pick-btn" disabled={disabled} onClick={() => input.current.click()}>
          <Icon name={kind === 'video' ? 'camera' : 'sound'} size={56} /><b>{label}</b><span>{t('optional')}</span>
        </button>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  )
}

export default function Upload() {
  const { t } = useLang()
  const nav = useNavigate()
  const [video, setVideo] = useState(null)
  const [audio, setAudio] = useState(null)
  const [right, setRight] = useState(null)
  const [two, setTwo] = useState(false)
  const [error, setError] = useState(null)
  const [sent, setSent] = useState(null)
  const busy = sent !== null
  const sound = audio || (two && right)
  const go = async () => {
    setError(null); setSent(0)
    try { nav(`/result/${(await api.createJob({ video, audio, audioRight: two ? right : null }, setSent)).job_id}`) }
    catch (e) { setError(t(e.status ? 'err_upload' : 'no_server')); setSent(null) }
  }
  return (
    <>
      <h1>{t('opt_upload')}</h1>
      <p className="lead">{t('upload_sub')}</p>
      <div className={`picks ${two ? 'three' : ''}`}>
        <Pick kind="video" label={t('up_video')} file={video} onFile={setVideo} disabled={busy} />
        <Pick kind="audio" label={t(two ? 'up_left' : 'up_audio')} file={audio} onFile={setAudio} disabled={busy} />
        {two && <Pick kind="audio" label={t('up_right')} file={right} onFile={setRight} disabled={busy} />}
      </div>
      <label className="switch"><input type="checkbox" checked={two} disabled={busy} onChange={(e) => setTwo(e.target.checked)} />{t('up_two')}</label>
      {!video && !sound ? <p className="note">{t('choose_one')}</p> : !sound ? <p className="note">{t('only_video')}</p> : !video && <p className="note">{t('only_audio')}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {busy && <div className="bar-box"><b>{t('uploading')} {Math.round(sent * 100)}%</b><div className="bar"><div style={{ width: `${sent * 100}%` }} /></div></div>}
      <button className="btn primary huge" disabled={busy || (!video && !sound)} onClick={go}><Icon name="play" />{t('start_analysis')}</button>
    </>
  )
}
