import { Link } from 'react-router-dom'
import { AlertCard, CameraChip, CowCounts, Icon, LivePicture, StatusBanner, StressStatus, useFarm } from '../components/farm.jsx'
import { useLang } from '../i18n.jsx'

export default function Home() {
  const { t } = useLang()
  const { farm } = useFarm()
  return (
    <>
      <StatusBanner />
      <div className="options">
        <Link className="option live" to="/live"><Icon name="camera" size={48} /><div><b>{t('opt_live')}</b><span>{t('opt_live_sub')}</span></div></Link>
        <Link className="option upload" to="/upload"><Icon name="upload" size={48} /><div><b>{t('opt_upload')}</b><span>{t('opt_upload_sub')}</span></div></Link>
      </div>
      <div className="two">
        <section className="card">
          <div className="head"><h2>{t('nav_live')}</h2><CameraChip /></div>
          <Link to="/live"><LivePicture /></Link>
        </section>
        <CowCounts />
      </div>
      <div className="two">
        <StressStatus />
        <section className="card">
          <div className="head"><h2>{t('recent_alerts')}</h2><Link to="/alerts">{t('see_all')}</Link></div>
          {farm?.alerts.length ? farm.alerts.map((a) => <AlertCard key={a.id} a={a} short />) : <p className="nothing">{t(farm ? 'no_recent' : 'no_server')}</p>}
        </section>
      </div>
    </>
  )
}
