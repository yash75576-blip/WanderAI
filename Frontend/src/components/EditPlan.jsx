import { useState } from 'react';
import { Loader2, Undo2, Wand2 } from 'lucide-react';

const EXAMPLES = ['Make day 1 cheaper', 'Swap the museum for something outdoors', 'Start later on day 2'];

/** A box to change the plan by typing. `onEdit` resolves to true when the change worked. */
export default function EditPlan({ onEdit, onUndo, busy, notes, error }) {
  const [text, setText] = useState('');
  const send = async (words) => {
    if (await onEdit(words)) setText('');
  };
  return (
    <div className="bg-white border border-gray-100 rounded-2xl p-5 shadow-sm mb-8">
      <form onSubmit={(e) => { e.preventDefault(); if (text.trim()) send(text.trim()); }}>
        <label htmlFor="edit-plan" className="flex items-center gap-2 font-serif text-xl text-[#1E3B34] mb-3">
          <Wand2 size={20} className="text-[#E99665]" /> Change this plan
        </label>
        <div className="flex flex-col sm:flex-row gap-3">
          <input
            id="edit-plan" value={text} maxLength={300} onChange={(e) => setText(e.target.value)} placeholder="Say what to change"
            className="flex-1 min-w-0 px-4 py-3 rounded-xl border border-gray-200 text-[#1E3B34] text-sm"
          />
          <button disabled={busy || !text.trim()} className="bg-[#1E3B34] disabled:opacity-60 text-white px-6 py-3 rounded-xl font-semibold text-sm flex items-center justify-center gap-2">
            {busy && <Loader2 size={16} className="animate-spin" />} Change it
          </button>
        </div>
      </form>
      <div className="flex flex-wrap gap-2 mt-3">
        {EXAMPLES.map((example) => (
          <button key={example} type="button" disabled={busy} onClick={() => send(example)} className="text-xs text-[#1E3B34] border border-gray-200 rounded-full px-4 py-2.5 hover:bg-gray-50 disabled:opacity-60">
            {example}
          </button>
        ))}
      </div>
      <div role="status">
        {notes.length > 0 && (
          <div className="mt-4 text-sm text-[#1E3B34] bg-orange-50 border border-orange-100 rounded-xl px-4 py-3">
            <ul className="space-y-1">{notes.map((note) => <li key={note}>{note}</li>)}</ul>
            {onUndo && (
              <button type="button" disabled={busy} onClick={onUndo} className="mt-1 flex items-center gap-1.5 font-semibold underline underline-offset-4 py-2">
                <Undo2 size={16} /> Undo
              </button>
            )}
          </div>
        )}
      </div>
      {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}
    </div>
  );
}
