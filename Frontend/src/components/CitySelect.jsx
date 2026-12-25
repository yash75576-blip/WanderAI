/** A plain select of every city, grouped by region. `empty` adds a first option with no value. */
export default function CitySelect({ id, cities, value, onChange, empty }) {
  const regions = [...new Set(cities.map((c) => c.region))].sort(
    (a, b) => b.includes('India') - a.includes('India') || a.localeCompare(b),
  );
  return (
    <select
      id={id}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="w-full px-4 py-3 rounded-xl border border-gray-200 bg-white text-[#1E3B34] font-semibold text-sm"
    >
      {empty && <option value="">{empty}</option>}
      {regions.map((region) => (
        <optgroup key={region} label={region}>
          {cities.filter((c) => c.region === region).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </optgroup>
      ))}
    </select>
  );
}
