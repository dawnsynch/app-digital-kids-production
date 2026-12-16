import { useNavigate } from 'react-router-dom'
import { ArrowRightIcon } from '../icons/Icons'

type ComingSoonPageProps = {
  title: string
  description: string
  icon: string
  returnTo?: string
}

export default function ComingSoonPage({ title, description, icon, returnTo = '/learner/dashboard' }: ComingSoonPageProps) {
  const navigate = useNavigate()

  return <section className="learner-coming-soon" aria-labelledby="coming-soon-title">
    <span className="learner-coming-soon__icon" aria-hidden="true">{icon}</span>
    <p>Coming Soon</p>
    <h1 id="coming-soon-title">{title}</h1>
    <span>{description}</span>
    <button type="button" className="learner-btn" onClick={() => navigate(returnTo)}>
      Return to Dashboard <ArrowRightIcon size={17} />
    </button>
  </section>
}
