import { Send } from 'lucide-react';
import { useState } from 'react';
import { useAppContext } from '../context/AppContext';
import { motion } from 'framer-motion';

export default function SearchBar({ initialQuery = '' }) {
  const { performSearch } = useAppContext();
  const [query, setQuery] = useState(initialQuery);

  const suggestions = [
    "A quiet long weekend in the mountains",
    "Where should I eat in Jaipur?",
    "Somewhere warm, slow and close to water"
  ];

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!query.trim()) return;
    performSearch(query, { category: 'All' });
  };

  const handleSuggestionClick = (suggestion) => {
    setQuery(suggestion);
    performSearch(suggestion, { category: 'All' });
  };

  return (
    <div className="w-full max-w-3xl flex flex-col gap-4 md:gap-6">
      
      {/* Search Input */}
      <form onSubmit={handleSubmit} className="relative flex items-center">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="I'm craving..."
          className="w-full bg-white rounded-full py-4 pl-6 pr-16 text-sm text-[#1E3B34] placeholder-gray-400 focus:outline-none focus:ring-4 focus:ring-[#E99665]/20 transition-all shadow-lg"
        />
        <motion.button 
          whileHover={{ scale: 1.08 }}
          whileTap={{ scale: 0.92 }}
          type="submit"
          aria-label="Search" className="absolute right-2 p-2.5 bg-[#E99665] hover:bg-[#d68555] text-white rounded-full transition-all shadow-md"
        >
          <Send size={16} strokeWidth={2.5} />
        </motion.button>
      </form>

      {/* Suggestion Tags */}
      <div className="flex flex-wrap items-center gap-2 md:gap-3">
        {suggestions.map((suggestion, idx) => (
          <motion.button
            key={idx}
            whileHover={{ scale: 1.04, backgroundColor: 'rgba(255, 255, 255, 0.15)' }}
            whileTap={{ scale: 0.96 }}
            onClick={() => handleSuggestionClick(suggestion)}
            className="bg-transparent border border-white/20 text-white/80 hover:text-white px-4 py-2.5 rounded-full text-xs font-medium text-left transition-all"
          >
            {suggestion}
          </motion.button>
        ))}
      </div>
      
    </div>
  );
}
