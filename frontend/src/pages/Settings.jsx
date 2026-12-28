import { useState } from 'react'
import { Link } from 'react-router-dom'
import { CameraChip, MonitorButton, useFarm } from '../components/farm.jsx'
import { api } from '../services/api.js'
import { useLang } from '../i18n.jsx'

export default function Settings() {
  const { t, lang, setLang } = useLang()
  const { farm } = useFarm()
  const [test, setTest] = useState(null)
  const send = async () => {
    setTest('loading')
    try { setTest((await api.telegramTest()).sent ? 'phone_ok' : 'phone_fail') } catch { setTest('phone_fail') }
  }
  return (
    <>
      <h1>{t('nav_settings')}</h1>
      <section className="card"><h2>{t('language')}</h2>
        <div className="btn-row">{[['en', 'English'], ['kn', 'ಕನ್ನಡ']].map(([k, name]) =>
          <button key={k} className={`btn big ${lang === k ? 'primary' : ''}`} aria-pressed={lang === k} onClick={() => setLang(k)}>{name}</button>)}</div>
      </section>
      <section className="card"><div className="head"><h2>{t('camera')}</h2><CameraChip /></div>
        {farm && farm.camera !== 'online' && <p>{t(`why_camera_${farm.camera}`)}</p>}
        <MonitorButton />
      </section>
      <section className="card"><h2>{t('phone')}</h2>
        <p>{t(farm?.telegram ? 'phone_on' : 'phone_off')}</p>
        {farm?.telegram && <button className="btn big" disabled={test === 'loading'} onClick={send}>{t('phone_test')}</button>}
        {test && <p role="status">{t(test)}</p>}
      </section>
      <section className="card"><h2>{t('advanced')}</h2><p>{t('advanced_sub')}</p>
        <Link className="btn" to="/advanced">{t('open')}</Link></section>
    </>
  )
}
