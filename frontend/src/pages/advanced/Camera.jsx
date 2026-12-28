import { Badge, Card, Stat, usePoll } from '../../components/ui.jsx'
import { api, fmtDate } from '../../services/api.js'

export default function Camera() {
  const [s, err] = usePoll(api.cctvStatus, [], 2000)
  if (err) return <div className="notice danger">{err}</div>
  if (!s) return <div className="empty">Loading…</div>
  return (
    <div className="stack">
      <div className="page-head"><div><h1>Camera (technical)</h1><p>RTSP recorder and live analysis.</p></div>
        <Badge tone={s.state === 'online' ? 'ok' : 'warn'}>{s.state}</Badge></div>
      <div className="grid grid-4">
        <Stat label="Analysed frames/s" value={s.live?.steps_per_s ?? '–'} sub="detector + tracking + behaviour" />
        <Stat label="Clips recorded" value={s.clips} sub={`${s.skipped} skipped · ${s.pending.total} waiting`} />
        <Stat label="Reconnects" value={s.reconnects} sub="since monitoring started" />
        <Stat label="Boxes" value={s.live?.total ?? '–'} sub={s.live?.unconfirmed ? 'hidden: general model sees no animal' : 'counted now'} />
      </div>
      <Card title="Details"><dl className="kv">
        <dt>Configured</dt><dd>{s.configured ? 'yes (.env)' : 'no – set CCTV_RTSP_MAIN_URL in .env'}</dd>
        <dt>Started</dt><dd>{fmtDate(s.started_at)}</dd><dt>Last clip</dt><dd>{fmtDate(s.last_clip_at)}</dd>
        <dt>Last stream message</dt><dd>{s.last_error || '–'}</dd><dt>Live analysis error</dt><dd>{s.live_error || '–'}</dd>
        <dt>Clip length</dt><dd>{s.settings.segment_s} s</dd>
        <dt>Annotated clip video</dt><dd>{s.settings.video_every_s ? `every ${s.settings.video_every_s} s` : 'off (the live view analyses the picture)'}</dd>
        <dt>Recordings kept</dt><dd>{s.settings.retention_hours} h, at most {s.settings.max_gb} GB; clips with alerts are kept</dd>
      </dl></Card>
    </div>
  )
}
