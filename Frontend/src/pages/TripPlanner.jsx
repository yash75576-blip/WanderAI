import { useEffect, useState } from 'react';
import { Bed, Car, Loader2, UtensilsCrossed, X } from 'lucide-react';
import { getCities, planTrip } from '../api/wanderai';
import { useAppContext } from '../context/AppContext';
import CitySelect from '../components/CitySelect';
import ReviewInsights from '../components/ReviewInsights';
import PlaceArt, { PhotoLabel } from '../components/PlaceArt';
import { formatPrice } from '../utils/price';

const PACES = [
  ['relaxed', 'Relaxed, 10 to 5'],
  ['balanced', 'Balanced, 9 to 7'],
  ['packed', 'Packed, 8 to 9'],
];
const field = 'w-full px-4 py-3 rounded-xl border border-gray-200 bg-white text-[#1E3B34] font-semibold text-sm';

function nextWeek() {
  const day = new Date();
  day.setDate(day.getDate() + 7);
  return `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}-${String(day.getDate()).padStart(2, '0')}`;
}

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
        <div className="w-14 shrink-0 text-sm font-bold text-[#1E3B34]">
          {stop.start}<br /><span className="font-medium text-gray-400">{stop.end}</span>
        </div>
        <div className="min-w-0 flex-1">
          <h4 className="font-bold text-gray-900">{place.name}</h4>
          <p className="text-sm text-gray-500">
            {place.category} · {formatPrice(place.cost, place.currency)}
            {stop.hours ? ` · Open ${stop.hours}` : ' · Check the opening hours'}
          </p>
          {place.matchReasons.length > 0 && (
            <p className="text-xs text-brand-700 mt-1">{place.matchReasons.map((r) => r.text).join(' · ')}</p>
          )}
        </div>
        <button onClick={() => onRemove(place.id)} aria-label={`Replace ${place.name}`} title="Replace this" className="self-start p-1 text-gray-400 hover:text-red-600">
          <X size={18} />
        </button>
      </li>
    </>
  );
}

export default function TripPlanner() {
  const { profile } = useAppContext();
  const [cities, setCities] = useState([]);
  const [trip, setTrip] = useState({ city_id: '', start_date: nextWeek(), days: 3, pace: 'balanced', travellers: 2, budget: '' });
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

  const submit = (e) => {
    e.preventDefault();
    build({ ...trip, days: Number(trip.days), travellers: Number(trip.travellers), budget: trip.budget || null, exclude: [] });
  };

  return (
    <div className="max-w-5xl mx-auto pb-12">
      <h1 className="text-3xl font-serif text-[#1E3B34] mb-2">Plan a trip</h1>
      <p className="text-gray-500 text-sm mb-8">
        Picks the activities that suit you best and fits them around opening hours, travel, lunch and your budget.
      </p>

      <form onSubmit={submit} className="bg-white border border-gray-100 rounded-3xl p-6 shadow-sm grid sm:grid-cols-2 lg:grid-cols-3 gap-5 mb-10">
        <label className="text-sm font-semibold text-gray-500 space-y-2" htmlFor="trip-city">
          <span>City</span>
          <CitySelect id="trip-city" cities={cities} value={trip.city_id} onChange={(city_id) => setTrip({ ...trip, city_id, budget: '' })} />
        </label>
        <label className="text-sm font-semibold text-gray-500 space-y-2">
          <span>First day</span>
          <input type="date" required value={trip.start_date} onChange={change('start_date')} className={field} />
        </label>
        <label className="text-sm font-semibold text-gray-500 space-y-2">
          <span>Days</span>
          <select value={trip.days} onChange={change('days')} className={field}>
            {[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}
          </select>
        </label>
        <label className="text-sm font-semibold text-gray-500 space-y-2">
          <span>Pace</span>
          <select value={trip.pace} onChange={change('pace')} className={field}>
            {PACES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="text-sm font-semibold text-gray-500 space-y-2">
          <span>Travellers</span>
          <input type="number" min="1" max="10" required value={trip.travellers} onChange={change('travellers')} className={field} />
        </label>
        <label className="text-sm font-semibold text-gray-500 space-y-2">
          <span>Budget for the whole trip ({currency})</span>
          <input type="number" min="1" value={trip.budget} onChange={change('budget')} placeholder="No limit" className={field} />
        </label>
        <button disabled={state.busy || !trip.city_id} className="sm:col-span-2 lg:col-span-3 bg-[#1E3B34] hover:bg-[#152a25] disabled:opacity-60 text-white py-3 rounded-xl font-semibold flex items-center justify-center gap-2">
          {state.busy && <Loader2 size={18} className="animate-spin" />} {state.busy ? 'Planning…' : 'Plan my trip'}
        </button>
        {state.error && <p role="alert" className="sm:col-span-2 lg:col-span-3 text-sm text-red-700">{state.error}</p>}
      </form>

      {plan && (
        <section aria-label="Your trip">
          <div className="relative rounded-3xl overflow-hidden h-56 mb-6">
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
                <details className="mt-3">
                  <summary className="cursor-pointer text-sm font-semibold text-[#1E3B34]">What guests say</summary>
                  <div className="mt-4"><ReviewInsights key={plan.hotel.id} hotelId={plan.hotel.id} /></div>
                </details>
              </div>
            </div>
          )}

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
