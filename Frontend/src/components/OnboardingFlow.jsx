import { useEffect, useState } from 'react';
import { useAppContext } from '../context/AppContext';
import { Compass, House, Sparkles, Map, Wallet, X } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import { getCities } from '../api/wanderai';
import CitySelect from './CitySelect';

// Asks a new traveller for their preferences. With `initial` and `onClose` it edits existing ones.
export default function OnboardingFlow({ initial, onClose }) {
  const { completeOnboarding } = useAppContext();
  const [step, setStep] = useState(1);
  const [preferences, setPreferences] = useState({
    homeCity: initial?.homeCity ?? '',
    categories: initial?.categories ?? [],
    budget: initial?.budget ?? 25000,
    regions: initial?.regions ?? []
  });
  const [cities, setCities] = useState([]);

  useEffect(() => {
    getCities().then(setCities).catch(() => {}); // the question is optional
  }, []);

  const MIN_BUDGET = 5000;
  const MID_BUDGET = 25000;
  const MAX_BUDGET = 50000;
  const CATEGORIES = ['Relaxation', 'Adventure', 'Culture', 'Wellness', 'Nightlife'];
  const REGIONS = ['North India', 'South India', 'West India', 'North-East India'];
  const budgetMarks = [
    { label: '₹5,000', value: MIN_BUDGET },
    { label: '₹25,000', value: MID_BUDGET },
    { label: '₹50,000+', value: MAX_BUDGET }
  ];

  const getBudgetMarkPosition = (value) => {
    return ((value - MIN_BUDGET) / (MAX_BUDGET - MIN_BUDGET)) * 100;
  };

  const handleNext = async () => {
    if (step < 4) setStep(step + 1);
    else if (await completeOnboarding(preferences)) onClose?.();
  };

  const toggleSelection = (key, value) => {
    setPreferences(prev => {
      const current = prev[key];
      if (current.includes(value)) {
        return { ...prev, [key]: current.filter(i => i !== value) };
      } else {
        return { ...prev, [key]: [...current, value] };
      }
    });
  };

  return (
    <div className="fixed inset-0 z-50 bg-[#FDFBF7]/80 backdrop-blur-sm flex items-center justify-center p-4">
      <motion.div 
        initial={{ opacity: 0, scale: 0.95, y: 20 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ type: 'spring', stiffness: 350, damping: 28 }}
        className="bg-white max-w-[540px] w-full rounded-[24px] shadow-2xl overflow-x-hidden overflow-y-auto max-h-[calc(100dvh-2rem)] flex flex-col md:min-h-[460px]"
      >
        
        {/* Header - Dark Green to match Home */}
        <div className="bg-[#1E3B34] pt-7 pb-6 px-6 md:pt-10 md:pb-8 md:px-8 text-white text-center relative overflow-hidden shrink-0">
          {onClose && (
            <button onClick={onClose} aria-label="Close" className="absolute top-4 right-4 z-20 p-2 text-white/70 hover:text-white">
              <X size={20} />
            </button>
          )}
          {/* Subtle logo background mark */}
          <div className="absolute -top-12 -right-12 opacity-10 rotate-[15deg]">
            <Compass size={140} strokeWidth={2.5} />
          </div>
          
          <div className="relative z-10 flex flex-col items-center">
            <Sparkles className="mb-4 text-white animate-bounce" size={28} />
            <h2 className="text-[1.35rem] font-bold tracking-tight mb-2">Let's personalize your experience</h2>
            <p className="text-white/80 text-[13px] font-medium">Tell us what you like, and our AI will do the rest.</p>
          </div>
        </div>

        {/* Content Body */}
        <div className="p-6 md:p-8 flex-1 flex flex-col justify-center">
          <AnimatePresence mode="wait">
            {step === 1 && (
              <motion.div
                key="step-1"
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -20 }}
                transition={{ duration: 0.25 }}
              >
                <label htmlFor="home-city" className="text-[17px] font-bold text-[#1E3B34] mb-3 flex items-center gap-2.5 tracking-tight">
                  <House size={20} /> Which city is closest to home?
                </label>
                <p className="text-sm text-gray-500 mb-5">
                  This helps the most with your first suggestions. You can leave it out.
                </p>
                <CitySelect
                  id="home-city"
                  cities={cities}
                  value={preferences.homeCity}
                  onChange={(homeCity) => setPreferences({ ...preferences, homeCity })}
                  empty="I'd rather not say"
                />
              </motion.div>
            )}

            {step === 2 && (
              <motion.div 
                key="step-2"
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -20 }}
                transition={{ duration: 0.25 }}
              >
                <h3 className="text-[17px] font-bold text-[#1E3B34] mb-6 flex items-center gap-2.5 tracking-tight">
                  <Map className="text-[#1E3B34]" size={20} /> What kind of trips do you enjoy?
                </h3>
                <div className="flex flex-wrap gap-3">
                  {CATEGORIES.map(cat => (
                    <motion.button
                      key={cat}
                      whileHover={{ scale: 1.04 }}
                      whileTap={{ scale: 0.95 }}
                      onClick={() => toggleSelection('categories', cat)}
                      className={`px-5 py-2.5 rounded-xl border font-semibold transition-colors text-[14px] ${
                        preferences.categories.includes(cat) 
                          ? 'border-[#1E3B34] bg-white text-[#1E3B34] shadow-sm' 
                          : 'border-gray-200 text-gray-600 hover:border-gray-300'
                      }`}
                    >
                      {cat}
                    </motion.button>
                  ))}
                </div>
              </motion.div>
            )}

            {step === 3 && (
              <motion.div 
                key="step-3"
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -20 }}
                transition={{ duration: 0.25 }}
              >
                <h3 className="text-[17px] font-bold text-[#1E3B34] mb-8 flex items-center gap-2.5 tracking-tight">
                  <Wallet className="text-[#1E3B34]" size={20} /> What's your typical budget?
                </h3>
                <div className="mb-4 px-2">
                  <div className="relative h-6 text-[#1E3B34] font-bold text-[15px] mb-4">
                    {budgetMarks.map(mark => (
                      <span
                        key={mark.value}
                        className={`absolute top-0 ${
                          mark.value === MIN_BUDGET
                            ? 'left-0'
                            : mark.value === MAX_BUDGET
                              ? 'right-0'
                              : '-translate-x-1/2'
                        }`}
                        style={
                          mark.value === MID_BUDGET
                            ? { left: `${getBudgetMarkPosition(mark.value)}%` }
                            : undefined
                        }
                      >
                        {mark.label}
                      </span>
                    ))}
                  </div>
                  <input 
                    type="range" 
                    min={MIN_BUDGET} 
                    max={MAX_BUDGET} 
                    step="1000"
                    value={preferences.budget}
                    onChange={(e) => setPreferences({ ...preferences, budget: Number(e.target.value) })}
                    className="w-full h-1.5 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-[#1E3B34]"
                  />
                  <div className="text-center mt-6 text-[#1E3B34] font-bold text-xl">
                    ₹{preferences.budget.toLocaleString('en-IN')}
                  </div>
                </div>
              </motion.div>
            )}

            {step === 4 && (
              <motion.div 
                key="step-4"
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -20 }}
                transition={{ duration: 0.25 }}
              >
                <h3 className="text-[17px] font-bold text-[#1E3B34] mb-6 flex items-center gap-2.5 tracking-tight">
                  <Compass className="text-[#1E3B34]" size={20} /> Any preferred regions?
                </h3>
                <div className="grid grid-cols-2 gap-3 md:gap-4">
                  {REGIONS.map(reg => (
                    <motion.button
                      key={reg}
                      whileHover={{ scale: 1.03 }}
                      whileTap={{ scale: 0.95 }}
                      onClick={() => toggleSelection('regions', reg)}
                      className={`p-4 rounded-xl border font-semibold transition-colors text-left text-[14px] ${
                        preferences.regions.includes(reg) 
                          ? 'border-[#1E3B34] bg-white text-[#1E3B34] shadow-sm' 
                          : 'border-gray-200 text-gray-600 hover:border-gray-300'
                      }`}
                    >
                      {reg}
                    </motion.button>
                  ))}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Footer */}
        <div className="p-5 md:p-6 border-t border-gray-100 flex shrink-0 sticky bottom-0 justify-between items-center bg-white">
          <div className="flex gap-2 items-center pl-2">
            {[1, 2, 3, 4].map(i => (
              <motion.div 
                key={i} 
                animate={{ width: i === step ? 24 : 6 }}
                transition={{ duration: 0.3 }}
                className={`h-1.5 rounded-full ${
                  i === step 
                    ? 'bg-[#1E3B34]' 
                    : 'bg-gray-300'
                }`} 
              />
            ))}
          </div>
          <motion.button 
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={handleNext}
            className="bg-[#1E3B34] hover:bg-[#152a25] text-white px-7 py-2.5 rounded-xl text-[14px] font-semibold shadow-sm transition-colors"
          >
            {step < 4 ? 'Next' : onClose ? 'Save' : 'Start Exploring'}
          </motion.button>
        </div>

      </motion.div>
    </div>
  );
}
