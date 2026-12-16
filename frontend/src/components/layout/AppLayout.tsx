import { useEffect, useState } from 'react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useUI } from '../ui/UIContext'
import FeatureStrip from './FeatureStrip'
import Header from './Header'
import MobileBottomNav from './MobileBottomNav'
import MobileTopBar from './MobileTopBar'
import Sidebar from './Sidebar'
import { useAuth } from '../../auth/AuthContext'

/**
 * The shared application shell: sidebar, header, routed page content and the
 * platform-highlights footer. Only the routed outlet changes between pages.
 */
export default function AppLayout() {
  const { notify } = useUI()
  const location = useLocation()
  const navigate = useNavigate()
  const { user } = useAuth()
  const learnerPrefix = user?.role === 'learner' ? '/learner' : ''
  const [navOpen, setNavOpen] = useState(false)

  const activePath = location.pathname.replace(/^\/learner/, '') || '/'
  const active = activePath.startsWith('/my-learning')
    ? 'library'
    : activePath.startsWith('/learn')
    ? 'learn'
    : activePath.startsWith('/practice')
      ? 'practice'
      : activePath.startsWith('/assignments')
        ? 'assignments'
      : activePath.startsWith('/coding-technology')
        ? 'coding'
        : activePath.startsWith('/ai-learning')
          ? 'ai'
        : activePath.startsWith('/bible')
          ? 'bible'
          : activePath.startsWith('/subjects')
            ? 'subjects'
            : activePath.startsWith('/achievements')
              ? 'achievements'
              : activePath.startsWith('/progress')
                ? 'progress'
                : activePath.startsWith('/profile')
                  ? 'profile'
                  : activePath.startsWith('/help')
                    ? 'help'
                    : activePath.startsWith('/settings')
                      ? 'settings'
            : 'home'

  useEffect(() => {
    document.body.classList.toggle('is-locked', navOpen)
    return () => document.body.classList.remove('is-locked')
  }, [navOpen])

  useEffect(() => {
    const content = document.querySelector<HTMLElement>('.app__content')
    if (content && window.matchMedia('(min-width: 1025px)').matches) content.scrollTo({ top: 0 })
    else window.scrollTo({ top: 0 })
  }, [location.pathname])

  const select = (id: string, label: string) => {
    if (id === 'home') {
      navigate(user?.role === 'learner' ? '/learner/dashboard' : '/')
      return
    }
    if (id === 'learn') {
      navigate(user?.role === 'learner' ? '/learner/my-learning' : '/learn')
      return
    }
    if (id === 'library' && user?.role === 'learner') {
      navigate('/learner/my-learning')
      return
    }
    if (id === 'practice') {
      navigate(`${learnerPrefix}/practice`)
      return
    }
    if (id === 'assignments' && user?.role === 'learner') {
      navigate('/learner/assignments')
      return
    }
    if (id === 'subjects') {
      navigate(`${learnerPrefix}/subjects`)
      return
    }
    if (id === 'coding') {
      navigate(user?.role === 'learner' ? '/learner/coding-technology' : '/coding-technology')
      return
    }
    if (id === 'ai' && user?.role === 'learner') {
      navigate('/learner/ai-learning')
      return
    }
    if (id === 'bible') {
      navigate(user?.role === 'learner' ? '/learner/bible-learning' : '/bible-learning')
      return
    }
    if (id === 'achievements') {
      navigate(user?.role === 'learner' ? '/learner/progress' : '/achievements')
      return
    }
    if (id === 'progress') {
      navigate(user?.role === 'learner' ? '/learner/progress' : '/progress')
      return
    }
    if (id === 'profile') {
      navigate(user?.role === 'learner' ? '/learner/profile' : '/profile')
      return
    }
    if (id === 'help') {
      navigate('/help')
      return
    }
    if (id === 'settings') {
      navigate('/settings')
      return
    }
    notify(`${label} selected`)
  }

  return (
    <div className="app">
      <a className="skip-link" href="#learner-main-content">Skip to main content</a>
      <MobileTopBar onMenu={() => setNavOpen(true)} />

      <div className="app__body">
        <div
          className={`app__scrim${navOpen ? ' is-open' : ''}`}
          onClick={() => setNavOpen(false)}
          aria-hidden="true"
        />
        <Sidebar
          active={active}
          onSelect={select}
          open={navOpen}
          onClose={() => setNavOpen(false)}
          learnerMode={user?.role === 'learner'}
        />

        <main className="app__content" id="learner-main-content" tabIndex={-1}>
          <Header />
          <Outlet />
          <FeatureStrip />
        </main>
      </div>

      <MobileBottomNav active={active === 'library' ? 'learn' : active} onSelect={select} />
    </div>
  )
}
