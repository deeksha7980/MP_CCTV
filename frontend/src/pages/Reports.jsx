import { useState } from 'react'
import { Link } from 'react-router-dom'
import { DaySummary, Icon, dayRows, downloadReport } from '../components/farm.jsx'
import { usePoll } from '../components/ui.jsx'
import { api } from '../services/api.js'
import { useLang } from '../i18n.jsx'

const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`

export default function Reports() {
  const { t, when, dayName } = useLang()
  const [day, setDay] = useState(iso(new Date()))
  const [shown, setShown] = useState(10)
  const [data] = usePoll(() => api.farmActivity(day), [day], 30000)
  const [jobs] = usePoll(() => api.jobs(shown, 0, 'upload'), [shown], 5000)
  const d = data?.day === day ? data : null
  const move = (n) => { const x = new Date(`${day}T12:00`); x.setDate(x.getDate() + n); setDay(iso(x)) }
  const report = () => downloadReport({ t, title: t('day_report'), subtitle: dayName(day), rows: dayRows(d, t), shares: d.shares, notes: [], file: `cowcare_${day}` })
  return (
    <>
      <h1>{t('nav_reports')}</h1>
      <p className="lead">{t('reports_sub')}</p>
      <section className="card">
        <h2>{t('day_report')}</h2>
        <div className="day-row">
          <button className="btn" onClick={() => move(-1)}>← {t('day_before')}</button>
          <b>{dayName(day)}</b>
          <button className="btn" disabled={day >= iso(new Date())} onClick={() => move(1)}>{t('day_after')} →</button>
        </div>
        <DaySummary d={d} />
        {d?.minutes > 0 && <div className="btn-row"><button className="btn primary big" onClick={report}><Icon name="download" />{t('dl_report')}</button></div>}
      </section>
      <section className="card">
        <div className="head"><h2>{t('my_uploads')}</h2><Link className="btn" to="/upload"><Icon name="upload" size={22} />{t('opt_upload')}</Link></div>
        {jobs && !jobs.items.length && <p className="nothing">{t('no_uploads')}</p>}
        <ul className="files">{jobs?.items.map((j) => (
          <li key={j.id}><Link to={`/result/${j.id}`}><Icon name={j.video_name ? 'camera' : 'sound'} />
            <span><b>{[j.video_name, j.audio_name, j.audio2_name].filter(Boolean).join(' · ')}</b><small>{when(j.created_at)}</small></span>
            <em className={j.status}>{t(`st_${j.status}`)}</em></Link></li>))}</ul>
        {jobs && jobs.total > shown && <button className="btn" onClick={() => setShown(shown + 20)}>{t('more')}</button>}
      </section>
    </>
  )
}
