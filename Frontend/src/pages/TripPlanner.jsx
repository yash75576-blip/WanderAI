import { useEffect, useState } from 'react';
import { Bed, Car, Loader2, UtensilsCrossed, X } from 'lucide-react';
import { getCities, planTrip, readTrip } from '../api/wanderai';
import { useAppContext } from '../context/AppContext';
import CitySelect from '../components/CitySelect';
import GroupEditor from '../components/GroupEditor';
import TripMap from '../components/TripMap';
import ReviewInsights from '../components/ReviewInsights';
import PlaceArt, { PhotoLabel } from '../components/PlaceArt';
import { formatPrice } from '../utils/price';

const PACES = [
  ['relaxed', 'Relaxed, 10 to 5'],
  ['balanced', 'Balanced, 9 to 7'],
  ['packed', 'Packed, 8 to 9'],
];
const THEME_NAMES = { family: 'family friendly', crowded: 'crowded places', quiet: 'quiet places', budget: 'low prices', religious: 'religious places', accessible: 'accessible places' };
const field = 'w-full px-4 py-3 rounded-xl border border-gray-200 bg-white text-[#1E3B34] font-semibold text-sm';

const EXAMPLES = [
  '3 days in Jaipur under ₹15,000 with kids',
  'A relaxed weekend in Udaipur for two, no crowds',
  'मनाली में 4 दिन, 6 लोग, 60 हज़ार तक',
];

function dateIn(days) {
  const day = new Date();
  day.setDate(day.getDate() + days);
  return `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}-${String(day.getDate()).padStart(2, '0')}`;
}

const newTrip = () => ({ city_id: '', start_date: dateIn(7), days: 3, pace: 'balanced', travellers: 2, budget: '', themes: [], avoid: [] });

function errorText(err) {
  const detail = err.response?.data?.detail;
  return typeof detail === 'string' ? detail : 'The trip could not be planned. Check the details and try again.';
}

function Stop({ stop, onRemove }) {
  const { place } = stop;
  return (
    <>
      {stop.lunch_before && (
        <li className="flex items-center gap-3 text-sm text-gray-500 py-2"><UtensilsCrossed size={16} /> Lunch, about an hour</li>
      )}
      <li className="flex items-center gap-3 text-sm text-gray-500 py-2"><Car size={16} /> About {stop.travel_minutes} min</li>
      <li className="flex gap-4 bg-white border border-gray-100 rounded-2xl p-4 shadow-sm">
        <div className="w-12 md:w-14 shrink-0 text-sm font-bold text-[#1E3B34]">
          {stop.start}<br /><span className="font-medium text-gray-400">{stop.end}</span>
        </div>
        <div className="min-w-0 flex-1">
          <h4 className="font-bold text-gray-900">{place.name}</h4>
          <p className="text-sm text-gray-500">
            {place.category} · {formatPrice(place.cost, place.currency)}
            {stop.hours ? ` · Open ${stop.hours}` : ' · Check the opening hours'}
          </p>
          {stop.suits.length > 0 && <p className="text-xs font-semibold text-[#C2410C] mt-1">For {stop.suits.join(', ')}</p>}
          {place.matchReasons.length > 0 && (
            <p className="text-xs text-brand-700 mt-1">{place.matchReasons.map((r) => r.text).join(' · ')}</p>
          )}
        </div>
        <button onClick={() => onRemove(place.id)} aria-label={`Replace ${place.name}`} title="Replace this" className="self-start -mt-2 -mr-2 p-2.5 text-gray-400 hover:text-red-600">
          <X size={18} />
        </button>
      </li>
    </>
  );
}

export default function TripPlanner() {
  const { profile } = useAppContext();
  const [cities, setCities] = useState([]);
  const [trip, setTrip] = useState(newTrip);
  const [sentence, setSentence] = useState('');
  const [notes, setNotes] = useState([]);
  const [people, setPeople] = useState([]);
  const [plan, setPlan] = useState(null);
  const [asked, setAsked] = useState(null); // the request behind the plan on screen
  const [state, setState] = useState({ busy: false, error: '' });

  useEffect(() => {
    getCities()
      .then((list) => {
        setCities(list);
        const first = list.find((c) => c.name === 'Jaipur') ?? list[0];
        setTrip((t) => ({ ...t, city_id: t.city_id || first.id }));
      })
      .catch(() => setState({ busy: false, error: 'The list of cities could not be loaded.' }));
  }, []);

  const change = (name) => (e) => setTrip({ ...trip, [name]: e.target.value });
  const currency = cities.find((c) => c.id === trip.city_id)?.currency ?? 'INR';

  const build = async (request) => {
    setState({ busy: true, error: '' });
    try {
      setPlan(await planTrip(request));
      setAsked(request);
      setState({ busy: false, error: '' });
    } catch (err) {
      setState({ busy: false, error: errorText(err) });
    }
  };

  const request = (t) => ({
    ...t,
    days: Number(t.days),
    travellers: Math.max(Number(t.travellers), 1 + people.length),
    budget: t.budget || null,
    exclude: [],
    companions: people.map(({ name, interests }) => ({ name: name.trim(), interests })),
  });
  const unready = people.some((p) => !p.name.trim() || !p.interests.length);

  const submit = (e) => {
    e.preventDefault();
    if (unready) setState({ busy: false, error: 'Give each person a name and at least one interest.' });
    else build(request(trip));
  };

  const read = async (text) => {
    setSentence(text);
    setPlan(null);
    setState({ busy: true, error: '' });
    try {
      const { notes: found, ...details } = await readTrip(text, dateIn(0));
      const said = Object.fromEntries(Object.entries(details).filter(([, value]) => value !== null));
      const next = { ...newTrip(), ...said };
      setTrip(next);
      setNotes(found);
      if (next.city_id && !unready) await build(request(next));
      else setState({ busy: false, error: '' });
    } catch (err) {
      setState({ busy: false, error: errorText(err) });
    }
  };

  const drop = (list, theme) => setTrip({ ...trip, [list]: trip[list].filter((t) => t !== theme) });

  return (
    <div className="max-w-5xl mx-auto pb-12">
      <h1 className="text-3xl font-serif text-[#1E3B34] mb-2">Plan a trip</h1>
      <p className="text-gray-500 text-sm mb-8">
        Picks the activities that suit you best and fits them around opening hours, travel, lunch and your budget.
      </p>

      <form
        onSubmit={(e) => { e.preventDefault(); if (sentence.trim()) read(sentence.trim()); }}
        className="bg-[#1E3B34] rounded-3xl p-6 mb-6"
      >
        <label htmlFor="trip-sentence" className="block text-white font-semibold mb-3">Describe your trip in one sentence, in English or Hindi</label>
        <div className="flex flex-col sm:flex-row gap-3">
          <input
            id="trip-sentence" value={sentence} maxLength={300} onChange={(e) => setSentence(e.target.value)}
            placeholder={EXAMPLES[0]} className="flex-1 min-w-0 px-4 py-3 rounded-xl text-[#1E3B34] text-sm"
          />
          <button disabled={state.busy || !sentence.trim()} className="bg-[#E99665] disabled:opacity-60 text-[#1E3B34] px-6 py-3 rounded-xl font-semibold text-sm">
            Plan it
          </button>
        </div>
        <div className="flex flex-wrap gap-2 mt-4">
          {EXAMPLES.map((text) => (
            <button key={text} type="button" disabled={state.busy} onClick={() => read(text)} className="text-xs text-white/90 border border-white/25 rounded-full px-4 py-2.5 text-left hover:bg-white/10">
              {text}
            </button>
          ))}
        </div>
      </form>
      {notes.length > 0 && (
        <ul role="status" className="mb-6 text-sm text-[#1E3B34] bg-orange-50 border border-orange-100 rounded-2xl px-5 py-4 space-y-1">
          {notes.map((note) => <li key={note}>{note}</li>)}
        </ul>
      )}
      <p className="text-gray-500 text-sm mb-3">Check or change the details here:</p>

      <form onSubmit={submit} className="bg-white border border-gray-100 rounded-3xl p-5 md:p-6 shadow-sm grid grid-cols-2 sm:grid-cols-2 lg:grid-cols-3 gap-5 mb-10">
        <label className="text-sm font-semibold text-gray-500 space-y-2 min-w-0 col-span-2 sm:col-span-1" htmlFor="trip-city">
          <span>City</span>
          <CitySelect id="trip-city" empty={!trip.city_id && "Choose a city"} cities={cities} value={trip.city_id} onChange={(city_id) => setTrip({ ...trip, city_id, budget: '' })} />
        </label>
        <label className="text-sm font-semibold text-gray-500 space-y-2 min-w-0 col-span-2 sm:col-span-1">
          <span>First day</span>
          <input type="date" required value={trip.start_date} onChange={change('start_date')} className={field} />
        </label>
        <label className="text-sm font-semibold text-gray-500 space-y-2 min-w-0">
          <span>Days</span>
          <select value={trip.days} onChange={change('days')} className={field}>
            {[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}
          </select>
        </label>
        <label className="text-sm font-semibold text-gray-500 space-y-2 min-w-0 col-span-2 sm:col-span-1 order-1 sm:order-none">
          <span>Pace</span>
          <select value={trip.pace} onChange={change('pace')} className={field}>
            {PACES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="text-sm font-semibold text-gray-500 space-y-2 min-w-0">
          <span>Travellers</span>
          <input type="number" min="1" max="10" required value={trip.travellers} onChange={change('travellers')} className={field} />
        </label>
        <label className="text-sm font-semibold text-gray-500 space-y-2 min-w-0 col-span-2 sm:col-span-1 order-1 sm:order-none">
          <span>Budget for the whole trip ({currency})</span>
          <input type="number" min="1" value={trip.budget} onChange={change('budget')} placeholder="No limit" className={field} />
        </label>
        <div className="col-span-2 lg:col-span-3 order-2 sm:order-none"><GroupEditor people={people} onChange={setPeople} /></div>
        {trip.themes.length + trip.avoid.length > 0 && (
          <div className="col-span-2 lg:col-span-3 order-2 sm:order-none flex flex-wrap gap-2">
            {[['themes', 'More'], ['avoid', 'No']].flatMap(([list, word]) => trip[list].map((theme) => (
              <button
                key={list + theme} type="button" onClick={() => drop(list, theme)} aria-label={`Remove: ${word} ${THEME_NAMES[theme] ?? theme}`}
                className={`flex items-center gap-1.5 text-xs font-semibold rounded-full px-4 py-2.5 ${list === 'avoid' ? 'bg-red-50 text-red-700' : 'bg-brand-50 text-brand-700'}`}
              >
                {word} {THEME_NAMES[theme] ?? theme} <X size={12} />
              </button>
            )))}
          </div>
        )}
        <button disabled={state.busy || !trip.city_id} className="col-span-2 lg:col-span-3 order-2 sm:order-none bg-[#1E3B34] hover:bg-[#152a25] disabled:opacity-60 text-white py-3 rounded-xl font-semibold flex items-center justify-center gap-2">
          {state.busy && <Loader2 size={18} className="animate-spin" />} {state.busy ? 'Planning…' : 'Plan my trip'}
        </button>
        {state.error && <p role="alert" className="col-span-2 lg:col-span-3 order-2 sm:order-none text-sm text-red-700">{state.error}</p>}
      </form>

      {plan && (
        <section aria-label="Your trip">
          <div className="relative rounded-3xl overflow-hidden h-64 md:h-56 mb-6">
            <PlaceArt city={plan.city.name} className="w-full h-full" />
            <div className="absolute inset-0 bg-gradient-to-t from-black/75 to-transparent" />
            <div className="absolute bottom-5 left-6 right-6 text-white">
              <h2 className="text-3xl font-serif">{plan.days.length} {plan.days.length === 1 ? 'day' : 'days'} in {plan.city.name}</h2>
              <p className="text-sm">
                {formatPrice(plan.costs.total, plan.currency)} in total: {formatPrice(plan.costs.stay, plan.currency)} stay,{' '}
                {formatPrice(plan.costs.activities, plan.currency)} activities. Food and transport are not included.
              </p>
            </div>
            <PhotoLabel city={plan.city.name} credit className="absolute top-4 right-5 text-right" />
          </div>

          {plan.hotel && (
            <div className="bg-white border border-gray-100 rounded-2xl p-5 shadow-sm flex gap-4 items-start mb-8">
              <Bed className="text-[#E99665] shrink-0" />
              <div className="flex-1 min-w-0">
                <h3 className="font-bold text-gray-900">{plan.hotel.name}</h3>
                <p className="text-sm text-gray-500">
                  {plan.hotel.tags.join(' · ')} · {formatPrice(plan.hotel.cost, plan.currency)} a night × {plan.nights}{' '}
                  {plan.nights === 1 ? 'night' : 'nights'} × {plan.rooms} {plan.rooms === 1 ? 'room' : 'rooms'}
                </p>
                <details className="mt-1">
                  <summary className="cursor-pointer py-2 text-sm font-semibold text-[#1E3B34]">What guests say</summary>
                  <div className="mt-4"><ReviewInsights key={plan.hotel.id} hotelId={plan.hotel.id} /></div>
                </details>
              </div>
            </div>
          )}

          {plan.group.length > 0 && (
            <div className="bg-white border border-gray-100 rounded-2xl p-5 shadow-sm mb-8">
              <h3 className="font-serif text-xl text-[#1E3B34] mb-1">How well it suits each of you</h3>
              <p className="text-sm text-gray-500 mb-4">100% is the best trip possible if it were planned only for that person.</p>
              <ul className="space-y-3">
                {plan.group.map((person, n) => (
                  <li key={n} className="text-sm">
                    <div className="flex justify-between gap-3 mb-1">
                      <span className="font-semibold text-gray-900 truncate">{person.name}</span>
                      <span className="text-gray-500 shrink-0">
                        {Math.round(person.share * 100)}%{person.matches > 0 && `, ${person.matches} ${person.matches === 1 ? 'stop' : 'stops'} ${n ? 'they' : 'you'} enjoy`}
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-gray-100"><div className="h-2 rounded-full bg-brand-500" style={{ width: `${Math.min(100, person.share * 100)}%` }} /></div>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <TripMap key={plan.days.flatMap((d) => d.stops.map((s) => s.place.id)).join()} plan={plan} />

          <div className="grid lg:grid-cols-2 gap-x-8 gap-y-10">
            {plan.days.map((day, n) => (
              <div key={day.date}>
                <h3 className="font-serif text-xl text-[#1E3B34] mb-2">
                  Day {n + 1}, {new Date(`${day.date}T12:00`).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' })}
                </h3>
                {day.stops.length ? (
                  <ul>
                    {day.stops.map((stop) => (
                      <Stop key={stop.place.id} stop={stop} onRemove={(id) => build({ ...asked, exclude: [...asked.exclude, id] })} />
                    ))}
                    <li className="text-sm text-gray-500 pt-3">Back at {plan.hotel ? 'the hotel' : 'the city centre'} by {day.back_by}</li>
                  </ul>
                ) : (
                  <p className="text-sm text-gray-500">A free day. Nothing else fits your dates and budget.</p>
                )}
              </div>
            ))}
          </div>
          <p className="text-xs text-gray-400 mt-8">
            Travel times are estimates from straight-line distance. Places and prices come from a synthetic hackathon dataset
            {profile?.preferences.homeCity ? '' : ', and the picks get better once you set your home city in Saved places'}.
          </p>
        </section>
      )}
    </div>
  );
}
