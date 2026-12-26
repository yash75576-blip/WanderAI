import { X, Sparkles, MapPin, Heart, Bookmark, ArrowRight } from 'lucide-react';
import { formatPrice } from '../utils/price';
import PlaceArt, { PhotoLabel } from './PlaceArt';
import ReviewInsights from './ReviewInsights';
import { useAppContext } from '../context/AppContext';
import { motion, AnimatePresence } from 'framer-motion';

export default function ItemDetailModal({ item, onClose }) {
  const { handleInteraction, likedIds, savedPlaces } = useAppContext();
  const liked = likedIds.includes(item.id);
  const saved = savedPlaces.some((place) => place.place_id === item.id);

  return (
    <AnimatePresence>
      {item && (
        <motion.div 
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.25 }}
          onClick={onClose}
          className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-black/60 backdrop-blur-md"
        >
          <motion.div 
            initial={{ opacity: 0, scale: 0.92, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.92, y: 20 }}
            transition={{ type: 'spring', stiffness: 350, damping: 28 }}
            onClick={(e) => e.stopPropagation()}
            className="bg-white w-full max-w-4xl max-h-[calc(100dvh-1.5rem)] sm:max-h-[90vh] overflow-y-auto overscroll-contain rounded-3xl shadow-2xl flex flex-col md:flex-row"
          >
            {/* On phones the close button stays in view while the details scroll. */}
            <div className="md:hidden sticky top-0 z-20 h-0">
              <button onClick={onClose} aria-label="Close" className="absolute top-3 right-3 p-2.5 bg-white/95 rounded-full shadow-md text-gray-800">
                <X size={20} />
              </button>
            </div>

            {/* Left: Image & Quick Actions */}
            <div className="w-full md:w-5/12 relative aspect-[4/3] shrink-0 md:shrink md:aspect-auto">
              <PlaceArt city={item.city} category={item.category} iconSize={96} className="w-full h-full min-h-[240px] md:absolute md:inset-0" />
              <PhotoLabel city={item.city} credit className="absolute top-4 left-4 right-16 md:right-4 text-left" />
              <div className="absolute bottom-4 left-4 right-4 flex gap-3">
                <motion.button 
                  whileHover={{ scale: 1.03 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={() => !liked && handleInteraction('feedback', item.id, true)}
                  className="flex-1 bg-white/90 backdrop-blur-md py-3 rounded-xl font-semibold text-gray-800 flex items-center justify-center gap-2 hover:bg-white hover:text-brand-600 transition-colors shadow-sm"
                >
                  <Heart size={18} className={liked ? 'fill-current' : ''} /> {liked ? 'Liked' : 'Like'}
                </motion.button>
                <motion.button 
                  whileHover={{ scale: 1.03 }}
                  whileTap={{ scale: 0.95 }}
                  onClick={() => handleInteraction('save', item.id)}
                  className="flex-1 bg-white/90 backdrop-blur-md py-3 rounded-xl font-semibold text-gray-800 flex items-center justify-center gap-2 hover:bg-white hover:text-brand-600 transition-colors shadow-sm"
                >
                  <Bookmark size={18} className={saved ? 'fill-current' : ''} /> {saved ? 'Saved' : 'Save'}
                </motion.button>
              </div>
            </div>

            {/* Right: Details */}
            <div className="w-full md:w-7/12 p-5 md:p-8 flex flex-col relative">
              <motion.button 
                whileHover={{ scale: 1.1, rotate: 90 }}
                whileTap={{ scale: 0.9 }}
                onClick={onClose}
                aria-label="Close" className="hidden md:flex absolute top-6 right-6 p-2 bg-gray-100 hover:bg-gray-200 rounded-full text-gray-600 transition-colors"
              >
                <X size={20} />
              </motion.button>

              <div className="flex gap-2 mb-4">
                <span className="bg-brand-50 text-brand-700 font-semibold px-3 py-1 rounded-full text-sm">
                  {item.category}
                </span>
                {item.rating != null && (
                  <div className="flex items-center gap-1 font-bold text-brand-700 bg-brand-50 px-2.5 py-1 rounded-full text-sm">
                    <span>★</span>
                    <span>{item.rating}</span>
                  </div>
                )}
              </div>

              <h2 className="text-2xl md:text-3xl font-bold text-gray-900 mb-2 leading-tight">
                {item.title}
              </h2>
              
              <div className="flex items-center text-gray-500 mb-6 gap-2 font-medium">
                <MapPin size={18} />
                <span>{item.location}</span>
              </div>

              <p className="text-gray-600 text-base md:text-lg mb-6 md:mb-8 leading-relaxed">
                {item.description}
              </p>

              {/* Explanation Breakdown */}
              <div className="bg-brand-50/50 border border-brand-100 rounded-2xl p-5 mb-8">
                <h3 className="font-bold text-brand-800 mb-4 flex items-center gap-2">
                  <Sparkles className="text-brand-500" /> Why this matches you
                </h3>
                <div className="space-y-4">
                  {item.matchReasons.map((reason, idx) => (
                    <div key={idx} className="flex gap-3 items-start">
                      <div className="w-6 h-6 rounded-full bg-brand-100 text-brand-600 flex items-center justify-center shrink-0 mt-0.5">
                        <ArrowRight size={14} />
                      </div>
                      <div>
                        <p className="font-semibold text-gray-800 text-sm capitalize">{reason.type}</p>
                        <p className="text-gray-600 text-sm">{reason.text}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {item.type === 'hotel' && <div className="mb-8"><ReviewInsights hotelId={item.id} /></div>}

              <div className="mt-auto pt-6 border-t border-gray-100 flex items-center justify-between">
                <div>
                  <p className="text-sm font-semibold text-gray-500 mb-1">Price from</p>
                  <div className="flex items-center gap-1 text-3xl font-bold text-gray-900">
                    <span>{formatPrice(item.price, item.currency)}</span>
                  </div>
                </div>
                <a
                  href={`https://www.openstreetmap.org/?mlat=${item.latitude}&mlon=${item.longitude}#map=15/${item.latitude}/${item.longitude}`}
                  target="_blank"
                  rel="noreferrer"
                  className="bg-brand-600 hover:bg-brand-700 text-white px-5 py-3 md:px-6 md:py-4 rounded-2xl font-bold md:text-lg shadow-lg shadow-brand-500/30 transition-colors"
                >
                  View on map
                </a>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
