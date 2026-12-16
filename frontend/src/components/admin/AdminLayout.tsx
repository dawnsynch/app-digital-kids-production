import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../../auth/AuthContext'

const links = [
  ['', 'Overview'], ['parents', 'Parents'], ['learners', 'Learners'], ['ai-usage', 'AI usage'],
  ['settings', 'System settings'], ['audit', 'Security audit'], ['system', 'System health'],
]

export default function AdminLayout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const signOut = async () => { await logout(); navigate('/admin/sign-in', { replace: true }) }
  return <div className="admin-shell">
    <a className="skip-link" href="#admin-main-content">Skip to main content</a>
    <aside className="admin-sidebar"><div className="admin-sidebar__brand"><span>DK</span><div><strong>Digital Kids</strong><small>System administration</small></div></div>
      <button className="admin-mobile-logout" type="button" onClick={() => void signOut()}>Secure logout</button>
      <nav aria-label="Administration">{links.map(([path, label]) => <NavLink key={label} end={!path} to={`/admin${path ? `/${path}` : ''}`}>{label}</NavLink>)}</nav>
      <div className="admin-sidebar__account"><small>Signed in as</small><strong>{user?.full_name}</strong><button type="button" onClick={() => void signOut()}>Secure logout</button></div>
    </aside>
    <main className="admin-main" id="admin-main-content" tabIndex={-1}><Outlet /></main>
  </div>
}
