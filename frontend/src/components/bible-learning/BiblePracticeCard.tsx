import type { BibleLearningTopic } from '../../api/types'
import { IMAGES } from '../../data/images'
import { ArrowRightIcon } from '../icons/Icons'

export default function BiblePracticeCard({ topic, onExplore }: { topic?: BibleLearningTopic; onExplore: () => void }) {
  return <section className="bible__practice">
    <h3 className="bible__practice-title">Put It Into Practice</h3>
    <h4 className="bible__practice-topic">{topic?.title || 'Christian Values'}</h4>
    <p className="bible__practice-sub">Reflect on a curated lesson and discuss how it applies in daily life.</p>
    {topic ? <p className="bible__practice-reference">{topic.scripture_references.join(' · ')}</p> : null}
    <p className="bible__practice-note">Reflection stays private and is not scored.</p>
    <button type="button" className="bible__practice-btn" onClick={onExplore}>Explore Topic <ArrowRightIcon size={17} /></button>
    <img className="bible__practice-art" src={IMAGES.bibleKindness} alt="" />
  </section>
}
