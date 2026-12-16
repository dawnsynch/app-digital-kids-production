import type { BibleLearningLibraryItem } from '../../api/types'
import { biblePrimaryAction, bibleStatusLabel } from '../../bible/bibleLearning'
import { IMAGES } from '../../data/images'
import { ArrowRightIcon, BookIcon } from '../icons/Icons'

export default function ContinueBibleCard({ item, onOpen, onQuiz, onExplore }: {
  item?: BibleLearningLibraryItem
  onOpen: (item: BibleLearningLibraryItem) => void
  onQuiz: (item: BibleLearningLibraryItem) => void
  onExplore: () => void
}) {
  const primary = item ? biblePrimaryAction(item) : undefined

  return <section className="bible__continue">
    <div className="bible__continue-body">
      <p className="bible__continue-label">{item ? 'Continue Bible Learning' : 'Start Bible Learning'}</p>
      <div className="bible__continue-head">
        <span className="bible__continue-badge" aria-hidden="true"><BookIcon size={19} /></span>
        <div>
          <h3 className="bible__continue-title">{item?.lesson_title || 'Choose your first Bible lesson'}</h3>
          <p className="bible__continue-desc">{item ? `${item.category} · ${item.topic}` : 'Explore a curated topic and create a learner-safe lesson.'}</p>
        </div>
      </div>
      {item ? <div className="bible__continue-facts"><span>{bibleStatusLabel(item.assessment_status)}</span><span>{item.scripture_references.join(' · ')}</span></div> : null}
      <div className="bible__continue-actions">
        <button type="button" className="bible__continue-btn" onClick={() => item ? onOpen(item) : onExplore()}>
          {item ? 'Open Lesson' : 'Explore Topics'} <ArrowRightIcon size={17} />
        </button>
        {item && primary ? <button type="button" className="bible__continue-secondary" onClick={() => onQuiz(item)}>
          {primary === 'resume_practice' ? 'Continue Quiz' : primary === 'view_feedback' ? 'View Feedback' : 'View Submission'}
        </button> : null}
      </div>
    </div>
    <div className="bible__continue-media" aria-hidden="true"><div className="bible__continue-art" style={{ backgroundImage: `url(${IMAGES.bibleDavidGoliath})` }} /></div>
  </section>
}
