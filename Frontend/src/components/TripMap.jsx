import { useState } from 'react';
import { Bed } from 'lucide-react';

const WIDTH = 400;
const HEIGHT = 280;
const EDGE = 34;
const GAP = 25; // least distance between two pins
const COLOURS = ['#0F766E', '#C2410C', '#1D4ED8', '#7E22CE', '#BE123C'];
const KM_PER_DEGREE = 111.2;

/** Puts every place on a flat map in kilometres, scaled to fit, and nudges overlapping pins apart. */
function layout(places) {
  const [lat0, lng0] = places[0].at;
  const flat = places.map(({ at: [lat, lng] }) => ({
    x: (lng - lng0) * KM_PER_DEGREE * Math.cos((lat0 * Math.PI) / 180),
    y: (lat0 - lat) * KM_PER_DEGREE,
  }));
  const [xs, ys] = [flat.map((p) => p.x), flat.map((p) => p.y)];
  const [left, top] = [Math.min(...xs), Math.min(...ys)];
  const [wide, high] = [Math.max(...xs) - left, Math.max(...ys) - top];
  const scale = Math.min((WIDTH - 2 * EDGE) / Math.max(wide, 1), (HEIGHT - 2 * EDGE) / Math.max(high, 1));
  const pins = flat.map((p) => ({
    x: (WIDTH - wide * scale) / 2 + (p.x - left) * scale,
    y: (HEIGHT - high * scale) / 2 + (p.y - top) * scale,
  }));
  for (let round = 0; round < 60; round += 1) {
    for (let a = 0; a < pins.length; a += 1) {
      for (let b = a + 1; b < pins.length; b += 1) {
        const [dx, dy] = [pins[b].x - pins[a].x, pins[b].y - pins[a].y];
        const apart = Math.hypot(dx, dy);
        if (apart < GAP) {
          const push = (GAP - apart) / 2;
          const [ux, uy] = apart > 0.01 ? [dx / apart, dy / apart] : [Math.cos(b), Math.sin(b)];
          pins[a].x -= ux * push; pins[a].y -= uy * push;
          pins[b].x += ux * push; pins[b].y += uy * push;
        }
      }
    }
    pins.forEach((p) => {
      p.x = Math.min(WIDTH - 14, Math.max(14, p.x));
      p.y = Math.min(HEIGHT - 14, Math.max(14, p.y));
    });
  }
  return { pins, scale };
}

/** The trip drawn from the dataset's coordinates, with no map service. */
export default function TripMap({ plan }) {
  const [only, setOnly] = useState(null); // one day, or every day
  const [picked, setPicked] = useState(null);
  const base = { at: plan.hotel?.at ?? plan.city.at, name: plan.hotel?.name ?? `${plan.city.name} centre` };
  const stops = plan.days.flatMap((day, d) => day.stops.map((s, n) => ({ at: s.at, name: s.place.name, start: s.start, d, n })));
  if (!stops.length) return null;

  const { pins, scale } = layout([base, ...stops]);
  const [home, ...rest] = pins;
  const shown = stops.map((s, i) => ({ ...s, ...rest[i], i })).filter((s) => only === null || s.d === only);
  const step = [0.5, 1, 2, 5, 10, 20].findLast((km) => km * scale <= WIDTH / 3) ?? 0.5;
  const tab = (value, label, colour) => (
    <button
      key={label} type="button" aria-pressed={only === value} onClick={() => { setOnly(value); setPicked(null); }}
      className={`flex items-center gap-1.5 text-xs font-semibold rounded-full px-3.5 py-2.5 md:px-3 md:py-1.5 border ${only === value ? 'bg-[#1E3B34] text-white border-[#1E3B34]' : 'bg-white text-gray-600 border-gray-200'}`}
    >
      {colour && <span className="w-2.5 h-2.5 rounded-full" style={{ background: colour }} />}{label}
    </button>
  );

  return (
    <section aria-label="Trip map" className="bg-white border border-gray-100 rounded-2xl p-4 md:p-5 shadow-sm mb-8">
      <div className="flex flex-wrap items-center gap-2 mb-4">
        <h3 className="font-serif text-xl text-[#1E3B34] w-full sm:w-auto sm:mr-3">Map</h3>
        {tab(null, 'All days')}
        {plan.days.map((day, d) => day.stops.length > 0 && tab(d, `Day ${d + 1}`, COLOURS[d]))}
      </div>
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="w-full max-w-2xl mx-auto block rounded-xl bg-[#F4F1EA]" role="group" aria-label="Stops and routes">
        {plan.days.map((day, d) => {
          const route = shown.filter((s) => s.d === d);
          if (!route.length) return null;
          const line = [home, ...route, home].map((p) => `${p.x},${p.y}`).join(' ');
          return <polyline key={day.date} points={line} fill="none" stroke={COLOURS[d]} strokeWidth="2" strokeOpacity="0.55" strokeDasharray="5 4" />;
        })}
        {shown.map((s) => (
          <g
            key={s.i} role="button" tabIndex={0} aria-label={`Day ${s.d + 1}, stop ${s.n + 1}: ${s.name}`} className="cursor-pointer"
            onClick={() => setPicked(s)} onFocus={() => setPicked(s)} onMouseEnter={() => setPicked(s)}
          >
            <circle cx={s.x} cy={s.y} r="11" fill={COLOURS[s.d]} stroke={picked?.i === s.i ? '#111827' : 'white'} strokeWidth="2" />
            <text x={s.x} y={s.y + 4} textAnchor="middle" fontSize="11" fontWeight="700" fill="white">{s.n + 1}</text>
          </g>
        ))}
        <g>
          <title>{base.name}</title>
          <circle cx={home.x} cy={home.y} r="12" fill="#1E3B34" stroke="white" strokeWidth="2" />
          <Bed x={home.x - 7} y={home.y - 7} width="14" height="14" color="white" />
        </g>
        <g stroke="#4B5563" strokeWidth="1.5">
          <path d={`M12 ${HEIGHT - 14}v4h${step * scale}v-4`} fill="none" />
        </g>
        <text x="12" y={HEIGHT - 18} fontSize="9" fill="#4B5563">{step} km</text>
        <text x={WIDTH - 12} y="16" textAnchor="end" fontSize="9" fill="#4B5563">North is up</text>
      </svg>
      <p aria-live="polite" className="text-sm text-[#1E3B34] font-semibold mt-3 min-h-5">
        {picked ? `Day ${picked.d + 1}, ${picked.start}: ${picked.name}` : 'Choose a stop to see its name.'}
      </p>
      <p className="text-xs text-gray-400 mt-1">
        Lines join the stops in order and are not roads. Pins that would overlap are moved slightly apart. The bed marks {plan.hotel ? 'your hotel' : 'the city centre'}.
      </p>
    </section>
  );
}
