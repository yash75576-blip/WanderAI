import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Loader2, X } from 'lucide-react';
import { editPlan, getCities, getTrip, planTrip, readTrip } from '../api/wanderai';
import CitySelect from '../components/CitySelect';
import GroupEditor from '../components/GroupEditor';
import EditPlan from '../components/EditPlan';
import PlanView from '../components/PlanView';
import TripActions from '../components/TripActions';
import { errorText, planTitle } from '../utils/trip';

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

const FAILED = 'The trip could not be planned. Check the details and try again.';

export default function TripPlanner() {
  const [params, setParams] = useSearchParams();
  const [cities, setCities] = useState([]);
  const [trip, setTrip] = useState(newTrip);
  const [sentence, setSentence] = useState('');
  const [notes, setNotes] = useState([]);
  const [people, setPeople] = useState([]);
  const [plan, setPlan] = useState(null);
  const [saved, setSaved] = useState(null); // the stored trip behind the plan, if any
  const [before, setBefore] = useState([]); // earlier versions of the plan, for undo
  const [editError, setEditError] = useState('');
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

  // The form follows the plan, so planning again starts from what is on screen.
  const show = (next) => {
    setPlan(next);
    setEditError('');
    const { city_id, start_date, days, pace, travellers, budget, themes, avoid } = next.request;
    setTrip({ city_id, start_date, days, pace, travellers, budget: budget ? Number(budget) : '', themes, avoid });
  };

  const wanted = params.get('trip');
  useEffect(() => {
    if (!wanted || String(saved?.id) === wanted) return;
    setState({ busy: true, error: '' });
    getTrip(wanted)
      .then((stored) => {
        setSaved(stored);
        setBefore([]);
        setPeople(stored.plan.request.companions.map((c, n) => ({ ...c, key: `saved ${n}` })));
        show(stored.plan);
        setState({ busy: false, error: '' });
      })
      .catch((err) => setState({ busy: false, error: errorText(err, 'That trip could not be opened.') }));
  }, [wanted]); // eslint-disable-line react-hooks/exhaustive-deps

  const edit = async (what) => {
    setState({ busy: true, error: '' });
    setEditError('');
    try {
      const next = await editPlan(plan, what, dateIn(0));
      setBefore([...before.slice(-19), plan]);
      show(next);
      return true;
    } catch (err) {
      setEditError(errorText(err, 'That change could not be made. Please try again.'));
      return false;
    } finally {
      setState({ busy: false, error: '' });
    }
  };
  const undo = () => {
    show(before.at(-1));
    setBefore(before.slice(0, -1));
  };

  const change = (name) => (e) => setTrip({ ...trip, [name]: e.target.value });
  const currency = cities.find((c) => c.id === trip.city_id)?.currency ?? 'INR';

  const build = async (request) => {
    setState({ busy: true, error: '' });
    try {
      show(await planTrip(request));
      setSaved(null);
      setBefore([]);
      setParams({}, { replace: true });
      setState({ busy: false, error: '' });
    } catch (err) {
      setState({ busy: false, error: errorText(err, FAILED) });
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
      setState({ busy: false, error: errorText(err, FAILED) });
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
        <PlanView plan={plan} title={saved?.title} reviews onReplace={(id) => edit({ replace: id })} busy={state.busy}>
          <EditPlan onEdit={(text) => edit({ text })} onUndo={before.length ? undo : null} busy={state.busy} notes={plan.notes ?? []} error={editError} />
          <TripActions
            key={saved?.id ?? `new ${planTitle(plan)}`} plan={plan} saved={saved} changed={saved?.plan.signature !== plan.signature}
            onSaved={(trip) => { setSaved(trip); setParams({ trip: trip.id }, { replace: true }); }}
          />
        </PlanView>
      )}
    </div>
  );
}
