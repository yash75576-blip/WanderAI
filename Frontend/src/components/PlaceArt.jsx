import {
  Bed, Building2, Landmark, Leaf, Martini, Mountain, PawPrint, ShoppingBag, Sparkles, Telescope, Utensils, Waves,
} from 'lucide-react';

// The dataset has no photos, so each category gets its own artwork instead of a misleading stock picture.
const STYLES = {
  Beach: [Waves, '#2A7F9E', '#8FD3DC'],
  Nature: [Leaf, '#2F6B4F', '#A6CF98'],
  Heritage: [Landmark, '#8C4A2F', '#E9B384'],
  Museum: [Building2, '#4B4A7A', '#B5B4E0'],
  Religious: [Sparkles, '#A65E1F', '#F2C879'],
  Pilgrimage: [Sparkles, '#A65E1F', '#F2C879'],
  Food: [Utensils, '#A63D40', '#F0A98F'],
  'Food Trail': [Utensils, '#A63D40', '#F0A98F'],
  Adventure: [Mountain, '#37506B', '#A9C1D9'],
  Wellness: [Leaf, '#3F7D6E', '#BFE3D0'],
  Nightlife: [Martini, '#3B2A5C', '#B58BD6'],
  Shopping: [ShoppingBag, '#9A4C74', '#EDB6CE'],
  Wildlife: [PawPrint, '#5C6B2F', '#CBD08F'],
  Viewpoint: [Telescope, '#3A5A8C', '#F2B79F'],
  Honeymoon: [Sparkles, '#A8445E', '#F5BFC5'],
};

export default function PlaceArt({ category, className = '', iconSize = 56 }) {
  const [Icon, from, to] = STYLES[category] ?? [Bed, '#1E3B34', '#E99665'];
  return (
    <div
      aria-hidden="true"
      className={`flex items-center justify-center ${className}`}
      style={{ background: `linear-gradient(135deg, ${from}, ${to})` }}
    >
      <Icon size={iconSize} strokeWidth={1.25} className="text-white/80" />
    </div>
  );
}
