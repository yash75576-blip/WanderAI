import { useState } from 'react';
import { useAppContext } from '../context/AppContext';
import { deleteMe } from '../api/wanderai';

export default function DeleteAccount() {
  const { handleLogout } = useAppContext();
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const remove = async () => {
    setBusy(true);
    setError('');
    try {
      await deleteMe();
      await handleLogout();
    } catch {
      setError('Your account could not be deleted. Please try again.');
      setBusy(false);
    }
  };

  if (!asking) {
    return (
      <button onClick={() => setAsking(true)} className="mt-8 py-2.5 text-sm text-red-700 underline underline-offset-4">
        Delete my account
      </button>
    );
  }
  return (
    <div role="alertdialog" aria-labelledby="delete-title" className="mt-8 bg-white border border-red-200 rounded-2xl p-6">
      <p id="delete-title" className="font-bold text-gray-900 mb-1">Delete your account for good?</p>
      <p className="text-sm text-gray-600 mb-4">This removes your account, preferences, history, saved places and saved trips. It cannot be undone.</p>
      {error && <p role="alert" className="text-sm text-red-700 mb-4">{error}</p>}
      <div className="flex flex-wrap gap-3">
        <button onClick={remove} disabled={busy} className="bg-red-700 hover:bg-red-800 text-white rounded-xl px-5 py-2.5 text-sm font-semibold disabled:opacity-70">
          {busy ? 'Deleting…' : 'Delete my account'}
        </button>
        <button onClick={() => setAsking(false)} disabled={busy} className="px-5 py-2.5 text-sm font-semibold">Keep it</button>
      </div>
    </div>
  );
}
