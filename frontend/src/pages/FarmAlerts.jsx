import { AlertCard, StatusBanner } from '../components/farm.jsx'
import { usePoll } from '../components/ui.jsx'
import { api } from '../services/api.js'
import { useLang } from '../i18n.jsx'

export default function FarmAlerts() {
  const { t } = useLang()
  const [data, error, setData] = usePoll(api.farmAlerts, [], 5000)
  const seen = async (id) => { await api.alertSeen(id); setData(await api.farmAlerts()) }
  return (
    <>
      <h1>{t('nav_alerts')}</h1>
      <p className="lead">{t('alerts_sub')}</p>
      <StatusBanner />
      {error ? null : !data ? <p>{t('loading')}</p> : data.items.length
        ? data.items.map((a) => <AlertCard key={a.id} a={a} onSeen={seen} />)
        : <section className="card"><p className="nothing">{t('no_alerts')}</p></section>}
    </>
  )
}
