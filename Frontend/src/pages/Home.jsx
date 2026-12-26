import { useEffect, useState } from 'react';
import { useAppContext } from '../context/AppContext';
import SearchBar from '../components/SearchBar';
import RecommendationGrid from '../components/RecommendationGrid';
import ItemDetailModal from '../components/ItemDetailModal';
import OnboardingFlow from '../components/OnboardingFlow';
import { Loader2, ArrowRight } from 'lucide-react';
import { motion } from 'framer-motion';

export default function Home() {
  const { profile, searching, results, searchQuery, performSearch } = useAppContext();
  const [selectedItem, setSelectedItem] = useState(null);

  // Initial load
  useEffect(() => {
    if (profile && !profile.isColdStart && results.length === 0) {
      performSearch('Discover', {});
    }
  }, [profile]);

  if (!profile) {
    return (
      <div className="flex justify-center items-center h-64">
        <Loader2 className="animate-spin text-brand-500" size={48} />
      </div>
    );
  }

  if (profile.isColdStart) {
    return <OnboardingFlow />;
  }

  // Get first name for greeting
  const firstName = profile.name?.split(' ')[0] ?? profile.email?.split('@')[0] ?? 'Traveller';
  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening';
  const greetingName = firstName.charAt(0).toUpperCase() + firstName.slice(1);

  return (
    <motion.div 
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="flex flex-col gap-10 md:gap-16 md:pb-12"
    >
      
      {/* Hero Banner Section */}
      <motion.section 
        initial={{ opacity: 0, scale: 0.98 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.5 }}
        className="bg-[#1E3B34] rounded-[24px] md:rounded-[32px] p-6 py-8 md:p-12 relative overflow-hidden shadow-xl"
      >
        {/* Subtle Background Circles */}
        <motion.div 
          animate={{ scale: [1, 1.05, 1], rotate: [0, 5, 0] }}
          transition={{ duration: 12, repeat: Infinity, ease: 'easeInOut' }}
          className="absolute top-0 right-0 -translate-y-1/4 translate-x-1/4 border-[0.5px] border-[#E99665]/20 rounded-full w-[400px] h-[400px]" 
        />
        <motion.div 
          animate={{ scale: [1, 1.08, 1], rotate: [0, -5, 0] }}
          transition={{ duration: 16, repeat: Infinity, ease: 'easeInOut' }}
          className="absolute top-0 right-0 -translate-y-1/4 translate-x-1/4 border-[0.5px] border-[#E99665]/20 rounded-full w-[500px] h-[500px]" 
        />
        
        <div className="relative z-10 max-w-2xl">
          <div className="text-[#E99665] text-[10px] font-bold tracking-[0.2em] mb-4 uppercase">
            {greeting}, {greetingName}
          </div>
          
          <h1 className="text-4xl md:text-5xl font-serif text-white tracking-tight leading-tight mb-4 md:mb-6">
            What are you<br />
            <span className="text-[#E99665] italic">curious about?</span>
          </h1>
          
          <p className="text-white/70 text-sm leading-relaxed mb-6 md:mb-10 max-w-md">
            Tell me the feeling, the place, or the tiny idea you can't shake. We'll take it from there.
          </p>
          
          <SearchBar />
        </div>
      </motion.section>

      {/* Results Section */}
      <section>
        <div className="flex flex-col sm:flex-row sm:justify-between sm:items-end gap-3 mb-6 md:mb-8">
          <div>
            <div className="text-[#E99665] text-[10px] font-bold tracking-[0.2em] mb-3 uppercase">
              {searchQuery ? 'Your search' : 'Picked for you'}
            </div>
            <h2 className="text-2xl md:text-3xl font-serif text-[#1E3B34] tracking-tight mb-2 break-words">
              {searchQuery ? `“${searchQuery}”` : 'Places to begin'}
            </h2>
            <p className="text-gray-500 text-sm">
              {searchQuery
                ? 'Ranked by what you asked for, then by what you tend to like.'
                : 'Based on your preferences and the places you like, save or skip.'}
            </p>
          </div>
          
          {searchQuery && <motion.button
            onClick={() => performSearch('Discover')}
            whileHover={{ x: 4 }}
            className="flex items-center gap-2 py-2 text-sm font-semibold text-[#1E3B34] hover:opacity-70 transition-opacity"
          >
            Back to my suggestions <ArrowRight size={16} />
          </motion.button>}
        </div>
        
        {searching ? (
          <div className="flex justify-center items-center h-64">
            <Loader2 className="animate-spin text-[#E99665]" size={48} />
          </div>
        ) : (
          <RecommendationGrid items={results} onItemClick={setSelectedItem} />
        )}
      </section>

      {/* Modal */}
      {selectedItem && (
        <ItemDetailModal 
          item={selectedItem} 
          onClose={() => setSelectedItem(null)} 
        />
      )}
    </motion.div>
  );
}
