import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiClient } from '../api/client'
import type { LearnerIdentity } from '../api/types'
import { useAuth } from '../auth/AuthContext'
import { ArrowRightIcon, UserIcon } from '../components/icons/Icons'
import LearnerPageHeader from '../components/learner/LearnerPageHeader'
import { IMAGES } from '../data/images'

export default function ProfilePage() {
  const { user, logoutLearner } = useAuth()
  const navigate = useNavigate()
  const [identity, setIdentity] = useState<LearnerIdentity | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadIdentity = useCallback(() => {
    let active = true
    setLoading(true)
    void apiClient.learnerIdentity()
      .then((value) => {
        if (!active) return
        setIdentity(value)
        setError('')
      })
      .catch(() => {
        if (active) setError('Your learner information could not be loaded. Please try again.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [])

  useEffect(() => loadIdentity(), [loadIdentity])

  const signOut = async () => {
    await logoutLearner()
    navigate('/learner/sign-in', { replace: true, state: { signedOut: true } })
  }

  const learner = identity?.learner
  const displayName = learner?.name || user?.full_name || 'Learner'

  return <div className="learner-page learner-profile-summary">
    <LearnerPageHeader icon={UserIcon} title="My Profile" subtitle="Your learner information and account actions." />

    {loading ? <section className="learner-panel learner-profile-summary__state" role="status">Loading your learner information…</section> : null}
    {error ? <section className="learner-panel learner-profile-summary__state learner-profile-summary__state--error" role="alert">
      <p>{error}</p>
      <button type="button" className="learner-btn" onClick={loadIdentity}>Try Again</button>
    </section> : null}

    {!loading && !error ? <>
      <section className="learner-panel learner-profile-summary__identity" aria-labelledby="learner-profile-name">
        <img src={IMAGES.avatar} alt="" />
        <div>
          <p>Verified learner</p>
          <h2 id="learner-profile-name">{displayName}</h2>
          <dl>
            <div><dt>Grade</dt><dd>{learner ? `Grade ${learner.grade}` : 'Managed by your parent'}</dd></div>
            {learner?.age_group ? <div><dt>Age group</dt><dd>{learner.age_group}</dd></div> : null}
          </dl>
        </div>
      </section>

      <section className="learner-panel learner-profile-summary__managed">
        <span aria-hidden="true">🛡️</span>
        <div><h2>Parent-managed information</h2><p>Your name, grade and account access are managed by your parent or guardian. Ask them if anything needs updating.</p></div>
      </section>

      <section className="learner-panel learner-profile-summary__actions" aria-label="Profile actions">
        <button type="button" className="learner-btn" onClick={() => navigate('/learner/progress')}>View My Progress <ArrowRightIcon size={17} /></button>
        <button type="button" className="learner-btn learner-btn--outline" onClick={() => void signOut()}>Log Out</button>
      </section>
    </> : null}
  </div>
}
