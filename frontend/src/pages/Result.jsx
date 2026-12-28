import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Banner, Icon, Shares, SoundLine, downloadReport } from '../components/farm.jsx'
import { usePoll } from '../components/ui.jsx'
import { api } from '../services/api.js'
import { useLang } from '../i18n.jsx'

export default function Result() {
  const { id } = useParams()
  const { t, when } = useLang()
  const [finished, setFinished] = useState(false)
  useEffect(() => setFinished(false), [id])
  const [data, error] = usePoll(() => api.job(id), [id], 1500, !finished)
  const job = data?.id === id ? data : null
  const done = ['completed', 'failed'].includes(job?.status)
  useEffect(() => { if (done) setFinished(true) }, [done])
  if (!job) return <p>{error ? t('from_deleted') : t('loading')}</p>
  const files = [job.video_name, job.audio_name, job.audio2_name].filter(Boolean).join(' · ')
  const cctv = job.source === 'cctv'
  const title = cctv ? t('the_clip') : t('result')
  const at = when(job.captured_at || job.created_at)

  if (!done) return (
    <>
      <h1>{t(job.status === 'queued' ? 'waiting_turn' : 'checking')}</h1>
      <section className="card bar-box">
        <b>{Math.round((job.progress || 0) * 100)}%</b>
        <div className="bar"><div style={{ width: `${(job.progress || 0) * 100}%` }} /></div>
        <p>{t('checking_help')}</p><p className="note">{files}</p>
      </section>
    </>
  )
  if (job.status === 'failed') return (
    <>
      <h1>{title}</h1>
      <Banner level="grey" title={t('failed')}>{t('failed_help')}</Banner>
      <div className="btn-row"><Link className="btn primary big" to="/upload">{t('again')}</Link>
        <Link className="btn big" to={`/jobs/${id}`}>{t('tech_details')}</Link></div>
    </>
  )
  const { level, video, sound } = job.simple
  const unsure = video.confirmed === false && video.cows > 0
  const cows = video.state !== 'completed' ? t(video.state === 'failed' ? 'video_failed' : 'video_none')
    : unsure ? t('unconfirmed') : video.cows ? video.cows : t('no_cows_video')
  const why = t(level === 'red' ? 'why_stress_call' : `res_why_${level}`)
  const headline = t(level === 'grey' ? 'res_grey' : `level_${level}`)
  const soundText = (s) => [t(`snd_${s.state}`), s.call && t(`call_${s.call}`)].filter(Boolean).join('. ')
  const act = ['red', 'orange'].includes(level)
  const report = () => downloadReport({
    t, title, subtitle: cctv ? at : `${at} · ${files}`, file: `cowcare_${id.slice(0, 8)}`, shares: unsure ? null : video.shares,
    rows: [[headline, why], [t('cows_seen'), cows], [t('stress_status'), soundText(sound)],
      ...Object.entries(sound.sides || {}).map(([k, s]) => [t(k), soundText(s)])],
    notes: act ? [`${t('what_do')}: ${t('do_stress_call')}`] : [],
  })
  return (
    <>
      <h1>{title}</h1>
      <p className="lead">{at}{!cctv && ` · ${files}`}</p>
      <Banner level={level} title={headline}>{why}</Banner>
      {act && <section className="card"><h2>{t('what_do')}</h2><p>{t('do_stress_call')}</p><p className="note">{t('hint')}</p></section>}
      {(cctv || video.state === 'completed') && (
        <section className="card"><h2>{t(cctv ? 'the_clip' : 'the_video')}</h2>
          <video controls preload="metadata" src={api.artifactUrl(id, job.video_name ? 'video' : 'clip')} />
        </section>)}
      <div className="two">
        <section className="card"><h2>{t('cows_seen')}</h2>
          {typeof cows === 'number' ? <p className="huge-number"><Icon name="cow" size={48} />{cows}</p> : <p className="nothing">{cows}</p>}
          {!unsure && video.shares && <><h3>{t('how_time')}</h3><Shares shares={video.shares} /></>}
        </section>
        <section className="card"><h2>{t('stress_status')}</h2>
          <SoundLine sound={sound} />
          {Object.entries(sound.sides || {}).map(([k, s]) => <div key={k}><h3>{t(k)}</h3><SoundLine sound={s} /></div>)}
          <p className="note">{t('hint')}</p>
        </section>
      </div>
      <div className="btn-row">
        <button className="btn primary big" onClick={report}><Icon name="download" />{t('dl_report')}</button>
        {job.video_name && video.state === 'completed' && <a className="btn big" href={api.artifactUrl(id, 'video', true)}><Icon name="download" />{t('dl_video')}</a>}
        {!cctv && <Link className="btn big" to="/upload"><Icon name="upload" />{t('again')}</Link>}
      </div>
      <Link className="quiet" to={`/jobs/${id}`}>{t('tech_details')}</Link>
    </>
  )
}
