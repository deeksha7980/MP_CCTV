import { Link, NavLink, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { useEffect } from 'react'
import { FarmProvider, Icon, useFarm } from './components/farm.jsx'
import { LangProvider, useLang } from './i18n.jsx'
import Home from './pages/Home.jsx'
import LiveCamera from './pages/LiveCamera.jsx'
import Activity from './pages/Activity.jsx'
import FarmAlerts from './pages/FarmAlerts.jsx'
import Reports from './pages/Reports.jsx'
import Settings from './pages/Settings.jsx'
import Upload from './pages/Upload.jsx'
import Result from './pages/Result.jsx'
import Overview from './pages/advanced/Overview.jsx'
import Jobs from './pages/advanced/Jobs.jsx'
import JobPage from './pages/advanced/JobPage.jsx'
import TechAlerts from './pages/advanced/Alerts.jsx'
import Camera from './pages/advanced/Camera.jsx'

const NAV = [['/', 'home', 'home'], ['/live', 'camera', 'live'], ['/activity', 'cow', 'activity'], ['/alerts', 'bell', 'alerts'],
  ['/reports', 'report', 'reports'], ['/settings', 'settings', 'settings']]

function Shell() {
  const { t, lang, setLang } = useLang()
  const { farm } = useFarm()
  const { pathname } = useLocation()
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])
  return (
    <>
      <header className="top">
        <Link to="/" className="brand"><Icon name="cow" size={36} /><span>CowCareAI<small>{t('app_sub')}</small></span></Link>
        <nav className="nav">{NAV.map(([to, icon, key]) => (
          <NavLink key={to} to={to} end={to === '/'}><Icon name={icon} size={26} /><span>{t(`nav_${key}`)}</span>
            {key === 'alerts' && farm?.unseen > 0 && <i className="dot">{farm.unseen}</i>}</NavLink>))}</nav>
        <button className="lang" lang={lang === 'en' ? 'kn' : 'en'} onClick={() => setLang(lang === 'en' ? 'kn' : 'en')}>{lang === 'en' ? 'ಕನ್ನಡ' : 'English'}</button>
      </header>
      <main><Outlet /></main>
    </>
  )
}

function Advanced() {
  return (
    <div className="advanced">
      <div className="tabs"><NavLink to="/advanced" end>System</NavLink><NavLink to="/advanced/camera">Camera</NavLink>
        <NavLink to="/advanced/jobs">All analyses</NavLink><NavLink to="/advanced/alerts">Alert rule and log</NavLink></div>
      <Outlet />
    </div>
  )
}

export default function App() {
  return (
    <LangProvider><FarmProvider><Routes><Route element={<Shell />}>
      <Route path="/" element={<Home />} />
      <Route path="/live" element={<LiveCamera />} />
      <Route path="/activity" element={<Activity />} />
      <Route path="/alerts" element={<FarmAlerts />} />
      <Route path="/reports" element={<Reports />} />
      <Route path="/settings" element={<Settings />} />
      <Route path="/upload" element={<Upload />} />
      <Route path="/new" element={<Navigate to="/upload" replace />} />
      <Route path="/result/:id" element={<Result />} />
      <Route element={<Advanced />}>
        <Route path="/advanced" element={<Overview />} />
        <Route path="/advanced/camera" element={<Camera />} />
        <Route path="/advanced/jobs" element={<Jobs />} />
        <Route path="/advanced/alerts" element={<TechAlerts />} />
        <Route path="/jobs/:id" element={<JobPage />} />
        <Route path="/jobs/:id/:tab" element={<JobPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Route></Routes></FarmProvider></LangProvider>
  )
}
