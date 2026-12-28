import { useRef } from 'react'
import { CameraChip, CowCounts, Icon, LivePicture, MonitorButton, StatusBanner, StressStatus, useFarm } from '../components/farm.jsx'
import { useLang } from '../i18n.jsx'

export default function LiveCamera() {
  const { t } = useLang()
  const { farm } = useFarm()
  const box = useRef(null)
  return (
    <>
      <div className="head"><h1>{t('nav_live')}</h1><CameraChip /></div>
      <StatusBanner />
      <section className="card">
        <div ref={box} className="stage"><LivePicture /></div>
        <p className="note">{farm?.live ? <b>{t('monitoring')}. </b> : null}{t('live_help')}</p>
        <div className="btn-row">
          <MonitorButton />
          {farm?.camera === 'online' && document.fullscreenEnabled &&
            <button className="btn big" onClick={() => box.current.requestFullscreen()}><Icon name="camera" />{t('full_screen')}</button>}
        </div>
      </section>
      <CowCounts />
      <StressStatus />
    </>
  )
}
