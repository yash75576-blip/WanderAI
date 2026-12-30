import { useState } from 'react';
import { Check, Copy, Download, Link2, Save } from 'lucide-react';
import { changeTrip, saveTrip, shareTrip, stopSharing } from '../api/wanderai';
import { downloadPdf } from '../utils/tripPdf';
import { errorText, planTitle } from '../utils/trip';

const button = 'flex items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-semibold disabled:opacity-60';
const quiet = `${button} bg-white border border-gray-200 text-[#1E3B34] hover:bg-gray-50`;

/** Save, share and download. `saved` is the stored trip, or null, and `changed` means the plan differs from it. */
export default function TripActions({ plan, saved, changed, onSaved }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);
  const [name, setName] = useState(saved?.title ?? planTitle(plan));

  const run = async (work, message) => {
    setBusy(true);
    setError('');
    try {
      await work();
    } catch (err) {
      setError(errorText(err, message));
    } finally {
      setBusy(false);
    }
  };
  const store = () => (saved ? changeTrip(saved.id, { plan, title: name }) : saveTrip({ plan, title: name }));
  const save = async () => onSaved(await store());
  const link = saved?.share_token && `${window.location.origin}/trip/${saved.share_token}`;
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      setError('Copying did not work. Select the link and copy it yourself.');
    }
  };
  const share = () => run(async () => {
    let trip = !saved || changed ? await store() : saved;
    try {
      trip = { ...trip, ...(await shareTrip(trip.id)) };
    } finally {
      onSaved(trip); // stored even if the link failed
    }
  }, 'The link could not be made. Please try again.');
  const upToDate = saved && !changed && name.trim() === saved.title;

  return (
    <div className="bg-white border border-gray-100 rounded-2xl p-5 shadow-sm mb-8">
      <label className="block text-sm font-semibold text-gray-500 mb-4">
        Trip name
        <input value={name} maxLength={120} onChange={(e) => setName(e.target.value)} className="mt-2 w-full px-4 py-3 rounded-xl border border-gray-200 text-[#1E3B34] text-sm" />
      </label>
      <div className="grid grid-cols-2 sm:flex gap-3">
        <button type="button" disabled={busy || upToDate} onClick={() => run(save, 'The trip could not be saved. Please try again.')} className={`${button} col-span-2 bg-[#1E3B34] text-white`}>
          {upToDate ? <><Check size={16} /> Saved</> : <><Save size={16} /> {saved ? 'Save changes' : 'Save trip'}</>}
        </button>
        {!link && <button type="button" disabled={busy} onClick={share} className={quiet}><Link2 size={16} /> Share link</button>}
        <button type="button" disabled={busy} onClick={() => run(() => downloadPdf(plan, name.trim() || planTitle(plan)), 'The PDF could not be made. Please try again.')} className={`${quiet} ${link ? 'col-span-2' : ''}`}>
          <Download size={16} /> Download PDF
        </button>
      </div>
      {link && (
        <div className="mt-4 text-sm">
          <div className="flex gap-2">
            <input readOnly aria-label="Share link" value={link} onFocus={(e) => e.target.select()} className="flex-1 min-w-0 px-4 py-3 rounded-xl border border-gray-200 bg-gray-50 text-[#1E3B34]" />
            <button type="button" onClick={copy} className={quiet}>{copied ? <Check size={16} /> : <Copy size={16} />} {copied ? 'Copied' : 'Copy'}</button>
          </div>
          <p className="text-gray-500 mt-2">
            Anyone with this link can see the trip and its name, but not who made it.{changed && ' Save your changes to show them there.'}
          </p>
          <button type="button" disabled={busy} onClick={() => run(async () => onSaved({ ...saved, ...(await stopSharing(saved.id)) }), 'Sharing could not be stopped. Please try again.')} className="py-2 font-semibold text-red-700 underline underline-offset-4">
            Stop sharing
          </button>
        </div>
      )}
      {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}
    </div>
  );
}
