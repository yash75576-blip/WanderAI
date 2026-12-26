import RecommendationCard from './RecommendationCard';
import { motion, AnimatePresence } from 'framer-motion';

export default function RecommendationGrid({ items, onItemClick }) {
  if (!items || items.length === 0) {
    return (
      <motion.div 
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="flex flex-col items-center justify-center py-20 text-center"
      >
        <div className="bg-gray-50 p-6 rounded-full mb-4">
          <span className="text-4xl">🏝️</span>
        </div>
        <h3 className="text-xl font-bold text-gray-800 mb-2">No recommendations found</h3>
        <p className="text-gray-500 max-w-sm">Try adjusting your filters or search query to find the perfect experience.</p>
      </motion.div>
    );
  }

  return (
    <motion.div 
      layout
      className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-1 lg:grid-cols-2 min-[1200px]:grid-cols-3 gap-6"
    >
      <AnimatePresence mode="popLayout">
        {items.map((item) => (
          <RecommendationCard key={item.id} item={item} onClick={onItemClick} />
        ))}
      </AnimatePresence>
    </motion.div>
  );
}
