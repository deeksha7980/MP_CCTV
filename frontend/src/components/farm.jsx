import { createContext, useContext, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../services/api.js'
import { useLang } from '../i18n.jsx'
import { usePoll } from './ui.jsx'

const PATHS = {
  home: 'M3 11 12 4l9 7M6 9.5V20h12V9.5M10 20v-6h4v6',
  camera: 'M3 7h12v10H3zM15 11l6-3v8l-6-3',
  cow: 'M6 7C4 7 3 6 3 4c2 0 3 1 4 2h10c1-1 2-2 4-2 0 2-1 3-3 3v4c0 2-1 3-1 5s-2 4-5 4-5-2-5-4-1-3-1-5zM10 16h.01M14 16h.01M9.5 11h.01M14.5 11h.01',
  bell: 'M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4',
  report: 'M6 3h9l4 4v14H6zM9 11h7M9 15h7M9 7h3',
  settings: 'M4 7h10M18 7h2M4 17h2M10 17h10M16 5v4M8 15v4',
  upload: 'M12 16V4M7 9l5-5 5 5M4 16v4h16v-4',
  sound: 'M4 10v4h4l5 4V6L8 10zM16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11',
  play: 'M7 4v16l13-8z',
  stop: 'M6 6h12v12H6z',
  check: 'M4 12.5 9.5 18 20 7',
  warn: 'M12 3 2 20h20zM12 10v4M12 17h.01',
  off: 'M3 3l18 18M9 7h6v5M3 7v10h12M15 11l6-3v8',
  download: 'M12 4v12M7 11l5 5 5-5M4 20h16',
  standing: 'M4 8h13l3 3h-3v3H6zM7 14v6M15 14v6',
  resting: 'M3 17h18M5 17v-3c0-2 2-3 4-3h6l4-2v5M8 7h4M16 5h2',
  eating: 'M12 21V9M12 13c-4 0-6-2-6-6 4 0 6 2 6 6M12 11c0-4 2-6 6-6 0 4-2 6-6 6',
  drinking: 'M12 3c4 5 6 8 6 11a6 6 0 0 1-12 0c0-3 2-6 6-11z',
  ruminating: 'M20 12a8 8 0 1 1-3-6.2M20 3v4h-4M12 8v4l3 2',
}
export function Icon({ name, size = 28 }) {
  return <svg className="icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={PATHS[name]} /></svg>
}

export const DOINGS = ['standing', 'resting', 'eating', 'drinking', 'ruminating']
const LEVEL_ICON = { green: 'check', orange: 'warn', red: 'warn', grey: 'off' }

// One shared poll of /api/farm/summary for all pages.
const Farm = createContext()
export function FarmProvider({ children }) {
  const [data, error, setData] = usePoll(api.farmSummary, [], 2000)
  return <Farm.Provider value={{ farm: error ? null : data, error, setData }}>{children}</Farm.Provider>
}
export const useFarm = () => useContext(Farm)

export function Banner({ level, title, children, action }) {
  const { t } = useLang()
  return (
    <section className={`banner ${level}`} role="status">
      <span className="banner-icon"><Icon name={LEVEL_ICON[level]} size={36} /></span>
      <div className="banner-text"><h2>{title || t(`level_${level}`)}</h2><p>{children}</p></div>
      {action}
    </section>
  )
}

export function StatusBanner() {
  const { t } = useLang()
  const { farm, error } = useFarm()
  if (error) return <Banner level="grey">{t('no_server')}</Banner>
  if (!farm) return <Banner level="grey" title={t('loading')} />
  const why = farm.reason === 'ok' && farm.live?.total === 0 ? 'why_ok_empty' : `why_${farm.reason}`
  return (
    <Banner level={farm.level} action={farm.level === 'red' && <Link className="btn big" to="/alerts">{t('see_alert')}</Link>}>
      {t(why)}{farm.reason === 'camera_offline' && <> {t('cable_help')}</>}
      {farm.level === 'red' && farm.camera !== 'online' && <> {t(`cam_${farm.camera}`)}.</>}
    </Banner>
  )
}

export function CameraChip() {
  const { t } = useLang()
  const { farm } = useFarm()
  if (!farm) return null
  return <span className={`chip ${farm.camera === 'online' ? 'on' : ''}`}><i />{t(`cam_${farm.camera}`)}</span>
}

// Newest camera picture, again and again. An old picture is never left on the screen as if it were live.
export function LivePicture() {
  const { t } = useLang()
  const { farm } = useFarm()
  const [src, setSrc] = useState(null)
  const online = farm?.camera === 'online'
  useEffect(() => {
    if (!online) return
    let stop = false, timer, url
    const tick = async () => {
      let wait = 150
      if (!document.hidden) {
        try {
          const res = await fetch('/api/cctv/frame.jpg', { cache: 'no-store' })
          if (!res.ok) throw new Error()
          const next = URL.createObjectURL(await res.blob())
          if (stop) { URL.revokeObjectURL(next); return }
          setSrc(next)
          if (url) URL.revokeObjectURL(url)
          url = next
        } catch { if (!stop) setSrc(null); wait = 1500 }
      }
      if (!stop) timer = setTimeout(tick, wait)
    }
    tick()
    return () => { stop = true; clearTimeout(timer); setSrc(null); if (url) URL.revokeObjectURL(url) }
  }, [online])
  if (online && src) return <img className="picture" src={src} alt={t('nav_live')} />
  return (
    <div className="picture empty-picture">
      <Icon name={farm && !['online', 'connecting'].includes(farm.camera) ? 'off' : 'camera'} size={56} />
      <div>{farm ? t(online ? 'loading' : `why_camera_${farm.camera}`) : t('no_server')}</div>
    </div>
  )
}

export function MonitorButton() {
  const { t } = useLang()
  const { farm, setData } = useFarm()
  const [busy, setBusy] = useState(false)
  if (!farm || farm.camera === 'not_set_up') return null
  const on = farm.camera !== 'off'
  const press = async () => {
    setBusy(true)
    try { await (on ? api.cctvStop() : api.cctvStart()); setData(await api.farmSummary()) } catch { /* the banner shows the state */ }
    setBusy(false)
  }
  return (
    <button className={`btn big ${on ? '' : 'primary'}`} onClick={press} disabled={busy}>
      <Icon name={on ? 'stop' : 'play'} />{busy ? t('stopping') : t(on ? 'stop' : 'start')}
    </button>
  )
}

export function CowCounts() {
  const { t } = useLang()
  const { farm } = useFarm()
  const live = farm?.live
  return (
    <section>
      <h2>{t('now')}</h2>
      <div className="counts">
        {['total', ...DOINGS].map((k) => (
          <div key={k} className={`count ${k}`}>
            <Icon name={k === 'total' ? 'cow' : k} size={34} />
            <b>{live ? live[k] : '–'}</b><span>{t(k)}</span>
          </div>
        ))}
      </div>
      <p className="note">{t(live ? 'in_picture' : 'no_live_data')}</p>
    </section>
  )
}

export function SoundLine({ sound }) {
  const { t, when } = useLang()
  const tone = { stressed: 'orange', calm: 'green' }[sound.state] || 'grey'
  return (
    <div className={`sound ${tone}`}>
      <Icon name="sound" size={34} />
      <div><b>{t(`snd_${sound.state}`)}</b>
        {sound.call && <div>{t(`call_${sound.call}`)}</div>}
        {sound.at && ['stressed', 'calm'].includes(sound.state) && <div className="note">{t('heard_at')} {when(sound.at)}</div>}
      </div>
    </div>
  )
}

export function StressStatus() {
  const { t } = useLang()
  const { farm } = useFarm()
  const sound = farm?.camera !== 'online' ? { state: 'unavailable' } : farm.sound || { state: 'waiting' }
  return <section className="card"><h2>{t('stress_status')}</h2><SoundLine sound={sound} /><p className="note">{t('hint')}</p></section>
}

export function Shares({ shares }) {
  const { t } = useLang()
  return (
    <div className="shares">
      {DOINGS.map((k) => (
        <div key={k} className="share"><Icon name={k} /><span>{t(k)}</span>
          <div className="share-bar"><div className={k} style={{ width: `${shares[k] * 100}%` }} /></div>
          <b>{Math.round(shares[k] * 100)}%</b></div>
      ))}
    </div>
  )
}

export function AlertCard({ a, onSeen, short }) {
  const { t, when } = useLang()
  const stress = a.kind === 'stress_call'
  return (
    <article className={`alert ${a.level} ${a.seen ? 'seen' : ''}`}>
      <span className="alert-icon"><Icon name={stress ? 'warn' : 'off'} size={32} /></span>
      <div>
        <h3>{t(`al_${a.kind}`)}</h3>
        <p className="note">{when(a.at)}{stress && <> · {t({ cctv: 'from_camera', upload: 'from_upload', deleted: 'from_deleted' }[a.source])}{a.file && `: ${a.file}`}</>}
          {stress && <> · {t(a.message_sent ? 'phone_sent' : 'phone_not_sent')}</>}</p>
        {!short && <>
          <p><b>{t('what_heard')}:</b> {t(stress ? 'why_stress_call' : 'det_camera_offline')}</p>
          <p><b>{t('what_do')}:</b> {t(stress ? 'do_stress_call' : 'cable_help')}</p>
          {stress && <p className="note">{t('hint')}</p>}
          <div className="btn-row">
            {a.job_id && <Link className="btn" to={`/result/${a.job_id}`}><Icon name="play" size={22} />{t('see_recording')}</Link>}
            {a.seen ? <span className="done"><Icon name="check" size={22} />{t('checked_done')}</span>
              : <button className="btn primary" onClick={() => onSeen(a.id)}><Icon name="check" size={22} />{t('checked')}</button>}
          </div>
        </>}
      </div>
    </article>
  )
}

export function DaySummary({ d }) {
  const { t } = useLang()
  if (!d) return <p>{t('loading')}</p>
  if (!d.minutes) return <p className="nothing">{t('not_watched')}</p>
  const rows = dayRows(d, t)
  return (
    <>
      <div className="facts">{rows.map(([k, v]) => <div key={k}><b>{v}</b><span>{k}</span></div>)}</div>
      {d.shares ? <><h3>{t('how_time')}</h3><Shares shares={d.shares} /></> : <p className="nothing">{t('no_day_data')}</p>}
    </>
  )
}
export const dayRows = (d, t) => [
  [t('watched_for'), d.minutes >= 60 ? `${Math.floor(d.minutes / 60)} ${t('hours')} ${d.minutes % 60} ${t('minutes')}` : `${d.minutes} ${t('minutes')}`],
  ...(d.average_cows === null ? [] : [[t('average_cows'), Math.round(d.average_cows)], [t('most_cows'), d.most_cows]]),
  [t('concerns'), d.concerns], [t('outages'), d.camera_outages]]

// A report is one small web page: opens on any phone or computer and can be printed.
export function downloadReport({ title, subtitle, rows, shares, notes, file, t }) {
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
  const table = (r) => `<table>${r.map(([k, v]) => `<tr><td>${esc(k)}</td><th>${esc(v)}</th></tr>`).join('')}</table>`
  const html = `<!doctype html><html lang="${document.documentElement.lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>${esc(title)}</title>
<style>body{font:18px/1.6 "Noto Sans Kannada","Nirmala UI",system-ui,sans-serif;max-width:680px;margin:32px auto;padding:0 16px;color:#2d2a22}h1{color:#2f5d3a;margin-bottom:0}table{width:100%;border-collapse:collapse;margin:20px 0}td,th{padding:10px 4px;border-bottom:1px solid #ddd3bd;text-align:left}th{text-align:right}.n{color:#6b6350;font-size:16px}</style>
<h1>CowCareAI</h1><h2>${esc(title)}</h2><p>${esc(subtitle)}</p>${table(rows)}
${shares ? `<h3>${esc(t('how_time'))}</h3>${table(DOINGS.map((k) => [t(k), `${Math.round(shares[k] * 100)}%`]))}` : ''}
${[...notes, t('hint')].map((n) => `<p class="n">${esc(n)}</p>`).join('')}</html>`
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([html], { type: 'text/html' }))
  a.download = `${file}.html`
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 10000)
}
