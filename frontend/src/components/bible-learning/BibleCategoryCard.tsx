import type { BibleLearningCategory } from '../../api/types'
import { IMAGES } from '../../data/images'

const CATEGORY_ART: Record<string, string> = {
  'bible-stories': IMAGES.bibleSkillStories,
  'life-and-teachings-of-jesus': IMAGES.bibleSkillLife,
  'christian-values': IMAGES.bibleSkillCharacter,
  'prayer-and-spiritual-growth': IMAGES.bibleSkillPrayer,
  'character-development': IMAGES.bibleSkillPeople,
  'bible-knowledge': IMAGES.bibleSkillMemory,
}

const CATEGORY_ICON: Record<string, string> = {
  'bible-stories': '📖',
  'life-and-teachings-of-jesus': '✝️',
  'christian-values': '💛',
  'prayer-and-spiritual-growth': '🙏',
  'character-development': '🌱',
  'bible-knowledge': '🧭',
}

export default function BibleCategoryCard({ category, selected, onSelect }: {
  category: BibleLearningCategory
  selected: boolean
  onSelect: () => void
}) {
  return <article className={`bible-category${selected ? ' is-selected' : ''}`}>
    <div className="bible-category__copy">
      <span className="bible-category__icon" aria-hidden="true">{CATEGORY_ICON[category.id] || '📚'}</span>
      <h3>{category.name}</h3>
      <p>{category.description}</p>
      <span className="bible-category__count">{category.topics.length} {category.topics.length === 1 ? 'topic' : 'topics'}</span>
      <button type="button" aria-pressed={selected} onClick={onSelect}>{selected ? 'Viewing Topics' : 'View Topics'}</button>
    </div>
    <div className="bible-category__media" aria-hidden="true">{CATEGORY_ART[category.id] ? <img src={CATEGORY_ART[category.id]} alt="" /> : null}</div>
  </article>
}
