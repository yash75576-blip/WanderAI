import { useEffect, useState } from 'react';
import { ThumbsDown, ThumbsUp } from 'lucide-react';
import { getHotelReviews } from '../api/wanderai';

const languageName = new Intl.DisplayNames(['en'], { type: 'language' });

function Side({ title, icon: Icon, colour, topics, total }) {
  return (
    <div>
      <h4 className={`flex items-center gap-2 font-bold text-sm mb-2 ${colour}`}><Icon size={16} /> {title}</h4>
      {topics.length === 0 && <p className="text-sm text-gray-500">Nothing stood out.</p>}
      {topics.map(({ topic, reviews, quotes }) => (
        <details key={topic} className="border-b border-gray-100 py-0.5 md:py-0 text-sm">
          <summary className="cursor-pointer py-2 text-gray-800">
            <span className="font-semibold">{topic}</span>{' '}
            <span className="text-gray-500">{reviews} of {total} reviews</span>
          </summary>
          <ul className="mt-2 space-y-2">
            {quotes.map((q) => (
              <li key={q.text} className="text-gray-600">
                <q lang={q.language}>{q.text}</q>
                <span className="block text-xs text-gray-400">
                  {languageName.of(q.language.split('-')[0])}, rated {q.rating}/10,{' '}
                  {new Date(`${q.stayed}T12:00`).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })}
                </span>
              </li>
            ))}
          </ul>
        </details>
      ))}
    </div>
  );
}

/** The pros and cons our review model found for one hotel. Mount with a `key` to switch hotels. */
export default function ReviewInsights({ hotelId }) {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    getHotelReviews(hotelId).then(setData).catch(() => setFailed(true));
  }, [hotelId]);

  if (failed) return <p className="text-sm text-gray-500">The reviews could not be loaded.</p>;
  if (!data) return <p className="text-sm text-gray-500">Reading the reviews…</p>;
  return (
    <section aria-label="What guests say">
      <p className="text-sm text-gray-500 mb-4">
        {data.reviews} reviews in {data.languages} {data.languages === 1 ? 'language' : 'languages'}, average {data.average}/10. Open a topic to read the guests&apos; words.
      </p>
      <div className="grid sm:grid-cols-2 gap-6">
        <Side title="Guests like" icon={ThumbsUp} colour="text-brand-700" topics={data.pros} total={data.reviews} />
        <Side title="Guests complain about" icon={ThumbsDown} colour="text-red-700" topics={data.cons} total={data.reviews} />
      </div>
    </section>
  );
}
