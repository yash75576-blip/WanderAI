import {
  Bed, Building2, Landmark, Leaf, Martini, Mountain, PawPrint, ShoppingBag, Sparkles, Telescope, Utensils, Waves,
} from 'lucide-react';
import photos from '../data/cityPhotos.json';

// The dataset's places are made up, so no photo can show them. Cards show the real city, labelled as such,
// and fall back to category artwork.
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

const photoPath = (city) => `/cities/${city.toLowerCase().replaceAll(' ', '-')}.webp`;

/** "Hawa Mahal, Jaipur", or just the city when the photo shows the whole town. */
export const photoName = (city) =>
  photos[city].landmark.normalize('NFD').replace(/\p{M}/gu, '') === city ? city : `${photos[city].landmark}, ${city}`;

/** Says what the photo really shows. With `credit`, also who took it and under which licence. */
export function PhotoLabel({ city, credit = false, className = '' }) {
  const photo = photos[city];
  if (!photo) return null;
  return (
    <p className={`text-[11px] font-medium text-white [text-shadow:0_1px_3px_rgb(0_0_0/0.9)] ${className}`}>
      City photo: {photoName(city)}
      {credit && (
        <>
          <br />
          <a href={photo.source} target="_blank" rel="noreferrer" className="underline">{photo.author}</a>
          {', '}
          <PhotoLicence photo={photo} />
          {', resized'}
        </>
      )}
    </p>
  );
}

export function PhotoLicence({ photo }) {
  return photo.license_url
    ? <a href={photo.license_url} target="_blank" rel="noreferrer" className="underline">{photo.license}</a>
    : photo.license;
}

export default function PlaceArt({ city, category, className = '', iconSize = 56 }) {
  if (photos[city]) {
    return <img src={photoPath(city)} alt="" loading="lazy" className={`object-cover ${className}`} />;
  }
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
