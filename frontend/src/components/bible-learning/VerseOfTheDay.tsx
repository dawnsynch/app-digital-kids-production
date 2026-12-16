import { IMAGES } from '../../data/images'

export default function VerseOfTheDay({ reference, topic, onExplore }: {
  reference?: string
  topic?: string
  onExplore: () => void
}) {
  return <section className="bible__verse">
    <div className="bible__verse-body">
      <div className="bible__verse-head"><span className="bible__verse-sun" aria-hidden="true">☀️</span><h3 className="bible__verse-title">Verse of the Day</h3><span className="bible__verse-today">Reference only</span></div>
      <div className="bible__verse-quote"><p>{reference || 'Choose a curated topic to begin.'}</p><p className="bible__verse-ref">{topic || 'Curated Scripture catalog'}</p><small>Read the passage in an approved Bible edition. No verse text is reproduced here.</small></div>
      <div className="bible__verse-actions"><button type="button" className="bible__verse-btn bible__verse-btn--filled" onClick={onExplore}>Explore This Topic</button></div>
    </div>
    <div className="bible__verse-media" aria-hidden="true"><div className="bible__verse-art" style={{ backgroundImage: `url(${IMAGES.bibleVerseBook})` }} /></div>
  </section>
}
