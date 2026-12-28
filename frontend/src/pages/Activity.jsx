import { CowCounts, DaySummary, Icon, useFarm } from '../components/farm.jsx'
import { usePoll } from '../components/ui.jsx'
import { api } from '../services/api.js'
import { useLang } from '../i18n.jsx'

export default function Activity() {
  const { t } = useLang()
  const { farm } = useFarm()
  const [day] = usePoll(() => api.farmActivity(), [], 30000)
  const cows = farm?.live?.cows
  return (
    <>
      <h1>{t('nav_activity')}</h1>
      <CowCounts />
      <section className="card">
        <h2>{t('each_cow')}</h2>
        {cows?.length ? (
          <ul className="cow-list">{cows.map((c) => (
            <li key={c.id}><Icon name="cow" /><b>{t('cow')} {c.id}</b><span className={`tag ${c.doing || ''}`}>{t(c.doing || 'doing_unknown')}</span></li>))}</ul>
        ) : <p className="nothing">{t(farm?.live ? 'no_cows_now' : 'no_live_data')}</p>}
        <p className="note">{t('cow_numbers')}</p>
      </section>
      <section className="card"><h2>{t('today')}</h2><DaySummary d={day} /></section>
    </>
  )
}
