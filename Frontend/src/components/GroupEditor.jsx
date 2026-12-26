import { Plus, Trash2 } from 'lucide-react';

const INTERESTS = {
  nature: 'Nature', beach: 'Beaches', food: 'Food', heritage: 'Heritage', museum: 'Museums', religious: 'Religious places',
  adventure: 'Adventure', wildlife: 'Wildlife', wellness: 'Wellness', shopping: 'Shopping', nightlife: 'Nightlife', viewpoint: 'Viewpoints',
};
const MOST = 5;

/** The other people the plan should suit, each with a name and interests. */
export default function GroupEditor({ people, onChange }) {
  const edit = (index, changes) => onChange(people.map((p, i) => (i === index ? { ...p, ...changes } : p)));
  const toggle = (index, kind) => {
    const { interests } = people[index];
    edit(index, { interests: interests.includes(kind) ? interests.filter((k) => k !== kind) : [...interests, kind] });
  };
  return (
    <fieldset className="space-y-4 min-w-0">
      <legend className="text-sm font-semibold text-gray-500 mb-2">Travelling with others? Add what they enjoy, and the plan will be fair to everyone.</legend>
      {people.map((person, index) => (
        <div key={person.key} className="border border-gray-100 rounded-2xl p-4">
          <div className="flex gap-3 mb-3">
            <input
              aria-label={`Name of person ${index + 2}`} placeholder="Name" required maxLength={40} value={person.name}
              onChange={(e) => edit(index, { name: e.target.value })}
              className="flex-1 min-w-0 px-4 py-2 rounded-xl border border-gray-200 text-sm text-[#1E3B34] font-semibold"
            />
            <button type="button" aria-label={`Remove ${person.name || `person ${index + 2}`}`} onClick={() => onChange(people.filter((_, i) => i !== index))} className="p-3 text-gray-400 hover:text-red-600">
              <Trash2 size={18} />
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            {Object.entries(INTERESTS).map(([kind, label]) => {
              const on = person.interests.includes(kind);
              return (
                <button
                  key={kind} type="button" aria-pressed={on} onClick={() => toggle(index, kind)}
                  className={`text-xs font-semibold rounded-full px-3.5 py-2.5 md:px-3 md:py-1.5 border ${on ? 'bg-[#1E3B34] text-white border-[#1E3B34]' : 'text-gray-600 border-gray-200'}`}
                >
                  {label}
                </button>
              );
            })}
          </div>
        </div>
      ))}
      {people.length < MOST && (
        <button
          type="button" onClick={() => onChange([...people, { key: crypto.randomUUID?.() ?? String(Math.random()), name: '', interests: [] }])}
          className="flex items-center gap-2 py-2.5 text-sm font-semibold text-[#1E3B34]"
        >
          <Plus size={16} /> Add a person
        </button>
      )}
    </fieldset>
  );
}
