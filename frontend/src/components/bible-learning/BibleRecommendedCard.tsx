import type { BibleLearningTopic } from '../../api/types'
import { IMAGES } from '../../data/images'
import { ArrowRightIcon } from '../icons/Icons'

export default function BibleRecommendedCard({ topic, onExplore }: { topic?: BibleLearningTopic; onExplore: () => void }) {
  return <section className="bible__recommended">
    <img className="bible__recommended-robot" src={IMAGES.kitoSidebar} alt="" />
    <div className="bible__recommended-text">
      <p className="bible__recommended-kicker">Curated next lesson</p>
      <h3 className="bible__recommended-title">Recommended for You</h3>
      <h4 className="bible__recommended-course">{topic?.title || 'Explore the Bible catalog'}</h4>
      <p className="bible__recommended-summary">{topic ? topic.scripture_references.join(' · ') : 'Choose from the learner-safe topics available for your grade.'}</p>
      <button type="button" className="bible__recommended-btn" onClick={onExplore}>View Topic <ArrowRightIcon size={17} /></button>
    </div>
    <img className="bible__recommended-art" src={IMAGES.bibleSkillPeople} alt="" />
  </section>
}
