import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getCities, getLikelyCities } from '../api/wanderai';
import { PhotoLicence, photoName } from '../components/PlaceArt';
import CitySelect from '../components/CitySelect';
import photos from '../data/cityPhotos.json';

const STEPS = [
  ['It reads your request', 'City, budget, star rating, length and things to avoid are picked out of the sentence, in English, Hindi, Tamil or Malayalam.'],
  ['It compares meanings', 'A small language model on our own server turns your words and every place into numbers. Close numbers mean similar ideas, even across languages.'],
  ['It predicts where you would go', 'Our own model learned from 12,339 past traveller actions. It uses your home city and what you like, save and skip.'],
  ['It ranks and explains', 'The signals are added up. In a search, your request counts for most and your taste settles close calls. Each reason on a card comes from a signal that counted.'],
];

const TRAINING = [
  ['Start from random numbers', 'Every city, region, category and place gets 8 random numbers. Together they describe what kind of traveller it suits.'],
  ['Hide a visit and guess', 'The model sees the earlier part of a traveller\'s history and must pick the next place out of all 1,260.'],
  ['Correct the mistake', 'Each wrong guess nudges the numbers so that the right place scores higher next time. This repeats six times over the whole history.'],
  ['Test on hidden visits', 'Each traveller\'s last visit was kept out of that training. Those hidden visits give the scores on the results page.'],
];

function Cards({ items }) {
  return (
    <ol className="grid sm:grid-cols-2 gap-5">
      {items.map(([title, text], n) => (
        <li key={title} className="bg-white border border-gray-100 rounded-2xl p-6 shadow-sm">
          <h3 className="font-bold text-gray-900 mb-2">{n + 1}. {title}</h3>
          <p className="text-sm text-gray-600 leading-relaxed">{text}</p>
        </li>
      ))}
    </ol>
  );
}

function TryTheModel() {
  const [cities, setCities] = useState([]);
  const [home, setHome] = useState('');
  const [visited, setVisited] = useState('');
  const [likely, setLikely] = useState([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    getCities()
      .then((list) => {
        setCities(list);
        setHome(list.find((c) => c.name === 'Kochi')?.id ?? '');
      })
      .catch(() => setFailed(true));
  }, []);

  useEffect(() => {
    let current = true;
    getLikelyCities(home, visited ? [visited] : [])
      .then((list) => current && (setLikely(list), setFailed(false)))
      .catch(() => current && setFailed(true));
    return () => { current = false; };
  }, [home, visited]);

  const top = likely[0]?.chance || 1;
  return (
    <div className="bg-white border border-gray-100 rounded-3xl p-6 md:p-8 shadow-sm grid md:grid-cols-2 gap-8">
      <div className="space-y-5">
        <div>
          <label htmlFor="try-home" className="block text-sm font-semibold text-gray-500 mb-2">Home city</label>
          <CitySelect id="try-home" cities={cities} value={home} onChange={setHome} empty="Unknown" />
        </div>
        <div>
          <label htmlFor="try-visited" className="block text-sm font-semibold text-gray-500 mb-2">A city they have been to</label>
          <CitySelect id="try-visited" cities={cities} value={visited} onChange={setVisited} empty="None yet" />
        </div>
        <p className="text-sm text-gray-500">These are live answers from the trained model, not an example written in advance.</p>
      </div>
      <div aria-live="polite">
        <h3 className="text-sm font-semibold text-gray-500 mb-3">Most likely next cities</h3>
        {failed ? <p className="text-sm text-red-700">The model could not be reached.</p> : (
          <ul className="space-y-2">
            {likely.map((c) => (
              <li key={c.id} className="grid grid-cols-[8.5rem_1fr_3rem] items-center gap-3 text-sm">
                <span className="truncate font-semibold text-gray-800">{c.name}</span>
                <span className="h-2.5 rounded-full bg-gray-100"><span className="block h-full rounded-full bg-brand-500" style={{ width: `${(c.chance / top) * 100}%` }} /></span>
                <span className="text-right text-gray-500">{(c.chance * 100).toFixed(1)}%</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

const heading = 'text-2xl font-serif text-[#1E3B34] mb-5';

export default function HowItWorks() {
  return (
    <div className="max-w-5xl mx-auto pb-12 space-y-14">
      <header>
        <h1 className="text-3xl font-serif text-[#1E3B34] mb-2">How it works</h1>
        <p className="text-gray-500 text-sm">Everything runs inside WanderAI. No outside AI service sees what you type.</p>
      </header>

      <section>
        <h2 className={heading}>From your words to a suggestion</h2>
        <Cards items={STEPS} />
      </section>

      <section>
        <h2 className={heading}>Try the model</h2>
        <TryTheModel />
      </section>

      <section>
        <h2 className={heading}>How our model was trained</h2>
        <Cards items={TRAINING} />
      </section>

      <section>
        <h2 className={heading}>How a trip is planned</h2>
        <p className="text-gray-600 leading-relaxed">
          Your matching activities are scored first. For each day, the planner works out every group of activities that can be
          finished in time, given opening hours, closed days, travel and lunch. It then joins the days without repeating anything
          and keeps the best total within your budget. Because it checks every group, no other choice of these activities scores
          higher under the same rules.
        </p>
      </section>

      <section>
        <h2 className={heading}>How a sentence or a group becomes a trip</h2>
        <p className="text-gray-600 leading-relaxed">
          Written rules find the city, dates, days, people, budget and interests in your sentence, in English or Hindi, and
          tell you what they had to assume. For a group, the planner compares every set of activities that fits your days. It
          picks the one where the least satisfied person still gets the most of their own ideal trip.
        </p>
      </section>

      <section>
        <h2 className={heading}>How hotel reviews become pros and cons</h2>
        <p className="text-gray-600 leading-relaxed">
          A second model of ours first learned good from bad on 24,000 sentences from real Booking.com guest reviews, then from the ratings on this dataset's 3,587 English reviews. A review has one rating but several
          sentences, so the model works out how much each sentence raises or lowers it. The same weights then score sentences
          in Hindi, Tamil, Malayalam, Bengali, Marathi and Telugu. Every pro and con shows the guests&apos; own words, so you can judge it yourself.
        </p>
      </section>

      <section>
        <h2 className={heading}>What it cannot do</h2>
        <ul className="list-disc pl-5 space-y-2 text-gray-600">
          <li>The hotels, activities and travellers are synthetic, made for a hackathon. You cannot book them.</li>
          <li>The model is good at the region and city, but not at guessing one exact place within a city.</li>
          <li>The review model tells praise from complaint in about 9 of 10 real review sentences it has never seen, so some remarks still land on the wrong side.</li>
          <li>Travel times are estimates. No live traffic or map service is used.</li>
        </ul>
        <Link to="/evaluate" className="inline-block mt-5 font-semibold text-[#1E3B34] underline underline-offset-4">See the measured results</Link>
      </section>

      <section>
        <h2 className={heading}>Photo credits</h2>
        <p className="text-sm text-gray-500 mb-4">Real city photos from Wikimedia Commons, resized. They show the city, not the listed place.</p>
        <ul className="grid sm:grid-cols-2 gap-x-8 gap-y-1 text-xs text-gray-500">
          {Object.entries(photos).map(([city, photo]) => (
            <li key={city}>
              <a href={photo.source} target="_blank" rel="noreferrer" className="underline">{photoName(city)}</a>: {photo.author}, <PhotoLicence photo={photo} />
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
