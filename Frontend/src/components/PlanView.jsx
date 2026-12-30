import { Bed, Car, UtensilsCrossed, X } from 'lucide-react';
import TripMap from './TripMap';
import ReviewInsights from './ReviewInsights';
import PlaceArt, { PhotoLabel } from './PlaceArt';
import { formatPrice } from '../utils/price';
import { planTitle } from '../utils/trip';

function Stop({ stop, onReplace, busy }) {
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
        {onReplace && (
          <button disabled={busy} onClick={() => onReplace(place.id)} aria-label={`Replace ${place.name}`} title="Replace this" className="self-start -mt-2 -mr-2 p-2.5 text-gray-400 hover:text-red-600 disabled:opacity-40">
            <X size={18} />
          </button>
        )}
      </li>
    </>
  );
}

/** A finished plan. `onReplace` shows an X on each stop, and `children` go under the picture. */
export default function PlanView({ plan, title = planTitle(plan), onReplace, busy, reviews = false, children }) {
  return (
    <section aria-label="Your trip">
      <div className="relative rounded-3xl overflow-hidden h-64 md:h-56 mb-6">
        <PlaceArt city={plan.city.name} className="w-full h-full" />
        <div className="absolute inset-0 bg-gradient-to-t from-black/75 to-transparent" />
        <div className="absolute bottom-5 left-6 right-6 text-white">
          <h2 className="text-3xl font-serif">{title}</h2>
          <p className="text-sm">
            {formatPrice(plan.costs.total, plan.currency)} in total: {formatPrice(plan.costs.stay, plan.currency)} stay,{' '}
            {formatPrice(plan.costs.activities, plan.currency)} activities. Food and transport are not included.
          </p>
        </div>
        <PhotoLabel city={plan.city.name} credit className="absolute top-4 right-5 text-right" />
      </div>

      {children}

      {plan.hotel && (
        <div className="bg-white border border-gray-100 rounded-2xl p-5 shadow-sm flex gap-4 items-start mb-8">
          <Bed className="text-[#E99665] shrink-0" />
          <div className="flex-1 min-w-0">
            <h3 className="font-bold text-gray-900">{plan.hotel.name}</h3>
            <p className="text-sm text-gray-500">
              {plan.hotel.tags.join(' · ')} · {formatPrice(plan.hotel.cost, plan.currency)} a night × {plan.nights}{' '}
              {plan.nights === 1 ? 'night' : 'nights'} × {plan.rooms} {plan.rooms === 1 ? 'room' : 'rooms'}
            </p>
            {reviews && <details className="mt-1">
              <summary className="cursor-pointer py-2 text-sm font-semibold text-[#1E3B34]">What guests say</summary>
              <div className="mt-4"><ReviewInsights key={plan.hotel.id} hotelId={plan.hotel.id} /></div>
            </details>}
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
                  <Stop key={stop.place.id} stop={stop} onReplace={onReplace} busy={busy} />
                ))}
                <li className="text-sm text-gray-500 pt-3">Back at {plan.hotel ? 'the hotel' : 'the city centre'} by {day.back_by}</li>
              </ul>
            ) : (
              <p className="text-sm text-gray-500">A free day.</p>
            )}
          </div>
        ))}
      </div>
      <p className="text-xs text-gray-500 mt-8">
        Travel times are estimates from straight-line distance. Places and prices come from a synthetic hackathon dataset.
      </p>
    </section>
  );
}
