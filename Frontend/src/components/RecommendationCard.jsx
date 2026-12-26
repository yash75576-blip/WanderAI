import { Heart, Bookmark, X, Sparkles, MapPin } from 'lucide-react';
import { useAppContext } from '../context/AppContext';
import { motion } from 'framer-motion';
import { formatPrice } from '../utils/price';
import PlaceArt, { PhotoLabel } from './PlaceArt';

export default function RecommendationCard({ item, onClick }) {
  const { handleInteraction, likedIds, savedPlaces } = useAppContext();
  const liked = likedIds.includes(item.id);
  const saved = savedPlaces.some((place) => place.place_id === item.id);

  const onLike = (e) => {
    e.stopPropagation();
    if (!liked) handleInteraction('feedback', item.id, true);
  };

  const onSave = (e) => {
    e.stopPropagation();
    handleInteraction('save', item.id);
  };

  const onSkip = (e) => {
    e.stopPropagation();
    handleInteraction('feedback', item.id, false);
  };

  return (
    <motion.div 
      layout
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.95 }}
      whileHover={{ y: -6 }}
      transition={{ duration: 0.35, ease: 'easeOut' }}
      onClick={() => {
        handleInteraction('click', item.id);
        onClick(item);
      }}
      className="group relative bg-white rounded-3xl overflow-hidden shadow-sm hover:shadow-xl transition-shadow duration-300 border border-gray-100 cursor-pointer flex flex-col h-full"
    >
      {/* Image Section */}
      <div className="relative aspect-[4/3] overflow-hidden">
        <PlaceArt city={item.city} category={item.category} className="w-full h-full transition-transform duration-500 group-hover:scale-105" />
        <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent opacity-60 group-hover:opacity-80 transition-opacity"></div>
        
        <PhotoLabel city={item.city} className="absolute bottom-3 left-4 right-4" />

        {/* Badges */}
        <div className="absolute top-4 left-4 flex flex-col gap-2">
          {item.isTopPick && (
            <motion.div 
              initial={{ scale: 0.8, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              className="bg-brand-500/90 backdrop-blur-md text-white text-xs font-bold px-3 py-1.5 rounded-full shadow-sm flex items-center gap-1"
            >
              <Sparkles size={12} /> Top Pick for You
            </motion.div>
          )}
          <div className="bg-white/90 backdrop-blur-md text-gray-800 text-xs font-semibold px-3 py-1.5 rounded-full shadow-sm w-fit">
            {item.category}
          </div>
        </div>

        {/* Quick Actions (Hover) */}
        <div className="absolute top-4 right-4 flex gap-2">
          <motion.button 
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            onClick={onSave}
            aria-label={saved ? 'Remove from saved places' : 'Save this place'}
            className={`p-2.5 rounded-full backdrop-blur-md shadow-sm transition-colors ${saved ? 'bg-brand-500 text-white' : 'bg-white/90 text-gray-600 hover:text-brand-600'}`}
          >
            <Bookmark size={18} className={saved ? 'fill-current' : ''} />
          </motion.button>
        </div>
      </div>

      {/* Content Section */}
      <div className="p-5 flex-1 flex flex-col">
        <div className="flex justify-between items-start gap-4 mb-2">
          <h3 className="font-bold text-lg text-gray-900 leading-tight group-hover:text-brand-700 transition-colors line-clamp-2">
            {item.title}
          </h3>
          {item.rating != null && (
            <div className="flex items-center gap-1 font-bold text-brand-700 bg-brand-50 px-2.5 py-1 rounded-xl">
              <span>★</span>
              <span>{item.rating}</span>
            </div>
          )}
        </div>

        <div className="flex items-center text-sm text-gray-500 mb-3 gap-1">
          <MapPin size={14} />
          <span>{item.location}</span>
        </div>

        <div className="flex flex-wrap gap-1.5 mb-4">
          {item.tags.slice(0, 3).map(tag => (
            <span key={tag} className="text-xs bg-gray-100 text-gray-600 px-2 py-1 rounded-md font-medium">
              {tag}
            </span>
          ))}
        </div>

        {/* Explanation Badge */}
        <div className="mt-auto bg-brand-50 border border-brand-100 rounded-xl p-3 mb-4">
          <p className="text-xs font-semibold text-brand-800 mb-1 flex items-center gap-1.5">
            <Sparkles size={12} /> Why you're seeing this
          </p>
          <ul className="text-xs text-brand-700/80 space-y-1 ml-4 list-disc marker:text-brand-300">
            {item.matchReasons.map((reason, idx) => (
              <li key={idx}>{reason.text}</li>
            ))}
          </ul>
        </div>

        {/* Footer Actions */}
        <div className="flex items-center justify-between mt-2 pt-4 border-t border-gray-100">
          <div className="flex items-center gap-0.5 text-lg font-bold text-gray-900">
            <span>{formatPrice(item.price, item.currency)}</span>
          </div>
          
          <div className="flex gap-2">
            <motion.button 
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={onSkip}
              className="px-4 py-2 rounded-xl text-sm font-semibold text-gray-500 hover:bg-gray-100 transition-colors flex items-center gap-1"
            >
              <X size={16} /> Skip
            </motion.button>
            <motion.button 
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.92 }}
              onClick={onLike}
              className={`px-4 py-2 rounded-xl text-sm font-semibold flex items-center gap-1 transition-colors ${liked ? 'bg-red-50 text-red-600' : 'bg-brand-600 text-white hover:bg-brand-700'}`}
            >
              <Heart size={16} className={liked ? 'fill-current' : ''} />
              {liked ? 'Liked' : 'Like'}
            </motion.button>
          </div>
        </div>
      </div>
    </motion.div>
  );
}
