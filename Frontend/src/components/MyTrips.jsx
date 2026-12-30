import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarDays, Link2, Trash2 } from 'lucide-react';
import { deleteTrip, getTrips } from '../api/wanderai';
import { formatPrice } from '../utils/price';
import { longDate } from '../utils/trip';

export default function MyTrips() {
  const [trips, setTrips] = useState(null);
  const [asking, setAsking] = useState(null); // the trip about to be deleted
  const [error, setError] = useState('');

  useEffect(() => {
    getTrips().then(setTrips).catch(() => setError('Your trips could not be loaded.'));
  }, []);

  const remove = async (id) => {
    setError('');
    try {
      await deleteTrip(id);
      setTrips((list) => list.filter((t) => t.id !== id));
    } catch {
      setError('The trip could not be deleted. Please try again.');
    }
    setAsking(null);
  };

  return (
    <section className="bg-white p-6 rounded-3xl shadow-sm border border-gray-100 mb-5 md:mb-8">
      <h2 className="flex items-center gap-2 mb-5 text-lg md:text-xl font-bold text-gray-900"><CalendarDays className="text-[#E99665]" /> Saved trips</h2>
      {error && <p role="alert" className="text-sm text-red-700 mb-3">{error}</p>}
      {trips?.length === 0 && (
        <p className="text-gray-500 text-sm">No saved trips yet. <Link to="/plan" className="inline-block py-2 font-semibold text-[#1E3B34] underline underline-offset-4">Plan one</Link></p>
      )}
      <ul className="grid md:grid-cols-2 gap-3">
        {trips?.map((trip) => (
          <li key={trip.id} className="bg-gray-50 rounded-xl flex items-start">
            <Link to={`/plan?trip=${trip.id}`} className="flex-1 min-w-0 p-4">
              <p className="font-semibold text-gray-800 text-sm break-words">{trip.title}</p>
              <p className="text-xs text-gray-500 mt-1">
                {trip.city}, from {longDate(trip.start_date)}, {trip.days} {trip.days === 1 ? 'day' : 'days'}, {formatPrice(trip.total, trip.currency)}
              </p>
              {trip.share_token && <p className="text-xs text-[#C2410C] mt-1 flex items-center gap-1"><Link2 size={12} /> Shared by link</p>}
            </Link>
            {asking === trip.id ? (
              <div className="p-2 flex flex-col text-xs font-semibold">
                <button onClick={() => remove(trip.id)} className="px-3 py-2.5 text-red-700">Delete</button>
                <button onClick={() => setAsking(null)} className="px-3 py-2.5 text-gray-600">Keep</button>
              </div>
            ) : (
              <button onClick={() => setAsking(trip.id)} aria-label={`Delete ${trip.title}`} className="p-4 text-gray-400 hover:text-red-600"><Trash2 size={16} /></button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
