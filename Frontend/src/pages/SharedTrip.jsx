import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Compass, Download, Loader2 } from 'lucide-react';
import { getSharedTrip } from '../api/wanderai';
import PlanView from '../components/PlanView';
import { downloadPdf } from '../utils/tripPdf';
import { errorText } from '../utils/trip';

/** A trip someone shared, for anyone with the link. */
export default function SharedTrip() {
  const { token } = useParams();
  const [plan, setPlan] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    getSharedTrip(token).then(setPlan).catch((err) => setError(errorText(err, 'This trip could not be loaded. Please try again.')));
  }, [token]);

  return (
    <div className="min-h-screen bg-[#FDFBF7] text-[#1E3B34] px-4 sm:px-6 py-6 md:py-10">
      <main className="max-w-5xl mx-auto">
        <div className="flex items-center justify-between gap-4 mb-6">
          <Link to="/" className="flex items-center gap-2 py-2">
            <span className="bg-[#E99665] p-1.5 rounded-lg"><Compass size={18} strokeWidth={2.5} /></span>
            <span className="font-medium text-lg tracking-tight">wanderai</span>
          </Link>
          <Link to="/signup" className="text-sm font-semibold underline underline-offset-4 py-2">Plan your own</Link>
        </div>
        {error && <p role="alert" className="py-20 text-center">{error}</p>}
        {!plan && !error && <Loader2 className="animate-spin mx-auto my-20 text-[#E99665]" size={40} />}
        {plan && (
          <PlanView plan={plan} title={plan.title}>
            <button
              onClick={() => downloadPdf(plan, plan.title).catch(() => setError('The PDF could not be made. Please try again.'))}
              className="mb-8 flex items-center gap-2 bg-white border border-gray-200 rounded-xl px-4 py-3 text-sm font-semibold"
            >
              <Download size={16} /> Download PDF
            </button>
          </PlanView>
        )}
      </main>
    </div>
  );
}
