import { useState, useEffect } from 'react';
import { useAppContext } from '../context/AppContext';
import { User, Settings, Bookmark, Loader2, Edit2, Check, X } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import DeleteAccount from '../components/DeleteAccount';
import MyTrips from '../components/MyTrips';
import PlaceArt from '../components/PlaceArt';
import OnboardingFlow from '../components/OnboardingFlow';
import { getCities } from '../api/wanderai';

export default function ProfilePanel() {
  const { profile, savedPlaces, updateProfile, refreshSavedPlaces } = useAppContext();
  const [editingName, setEditingName] = useState(false);
  const [nameInput, setNameInput] = useState('');
  const [editingPrefs, setEditingPrefs] = useState(false);
  const [cities, setCities] = useState([]);

  useEffect(() => {
    refreshSavedPlaces();
    getCities().then(setCities).catch(() => {});
  }, []);

  if (!profile) {
    return (
      <div className="flex justify-center items-center h-64">
        <Loader2 className="animate-spin text-[#E99665]" size={48} />
      </div>
    );
  }

  const startEditName = () => {
    setNameInput(profile.name ?? '');
    setEditingName(true);
  };

  const saveName = async () => {
    if (nameInput.trim()) {
      await updateProfile(nameInput.trim());
    }
    setEditingName(false);
  };

  const cancelEdit = () => setEditingName(false);

  const prefs = profile.preferences;

  return (
    <motion.div
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4 }}
      className="max-w-4xl mx-auto"
    >
      {/* Header */}
      <div className="flex items-center gap-4 mb-8">
        <motion.div
          whileHover={{ scale: 1.08, rotate: 5 }}
          className="w-14 h-14 md:w-16 md:h-16 shrink-0 bg-[#E99665]/20 text-[#E99665] rounded-full flex items-center justify-center shadow-sm"
        >
          <User size={32} />
        </motion.div>
        <div className="min-w-0 flex-1">
          {editingName ? (
            <div className="flex items-center gap-2">
              <input
                autoFocus
                value={nameInput}
                onChange={(e) => setNameInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') saveName(); if (e.key === 'Escape') cancelEdit(); }}
                className="min-w-0 flex-1 text-2xl font-bold text-gray-900 border-b-2 border-[#1E3B34] outline-none bg-transparent"
              />
              <button onClick={saveName} aria-label="Save name" className="p-2.5 text-green-600 hover:text-green-700"><Check size={20} /></button>
              <button onClick={cancelEdit} aria-label="Cancel" className="p-2.5 text-gray-400 hover:text-gray-600"><X size={20} /></button>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <h1 className="text-2xl md:text-3xl font-bold text-gray-900 break-words min-w-0">{profile.name}</h1>
              <button onClick={startEditName} aria-label="Change your name" className="p-2.5 text-gray-400 hover:text-[#1E3B34] transition-colors">
                <Edit2 size={16} />
              </button>
            </div>
          )}
          <p className="text-gray-500 text-sm truncate">{profile.email}</p>
        </div>
      </div>

      <MyTrips />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5 md:gap-8">
        {/* Preferences */}
        <motion.div
          whileHover={{ y: -4 }}
          transition={{ duration: 0.3 }}
          className="bg-white p-6 rounded-3xl shadow-sm hover:shadow-md transition-shadow border border-gray-100"
        >
          <div className="flex items-center gap-2 mb-6 text-lg md:text-xl font-bold text-gray-900">
            <Settings className="text-[#E99665]" /> Current Preferences
            <button onClick={() => setEditingPrefs(true)} className="ml-auto py-2 text-sm font-semibold text-[#1E3B34] underline underline-offset-4">
              Change
            </button>
          </div>

          <div className="space-y-6">
            <div>
              <p className="text-sm font-semibold text-gray-500 mb-2">Home City</p>
              <p className="font-bold text-gray-900">{cities.find((c) => c.id === prefs.homeCity)?.name ?? 'Not set'}</p>
            </div>

            <div>
              <p className="text-sm font-semibold text-gray-500 mb-2">Preferred Categories</p>
              <div className="flex flex-wrap gap-2">
                {prefs.categories.length > 0 ? (
                  prefs.categories.map((cat) => (
                    <span key={cat} className="bg-[#E99665]/10 text-[#1E3B34] px-3 py-1 rounded-lg text-sm font-medium">
                      {cat}
                    </span>
                  ))
                ) : (
                  <span className="text-gray-400 text-sm">None set</span>
                )}
              </div>
            </div>

            <div>
              <p className="text-sm font-semibold text-gray-500 mb-2">Budget Target</p>
              <p className="text-2xl font-bold text-gray-900">₹{prefs.budget.toLocaleString('en-IN')}</p>
            </div>

            <div>
              <p className="text-sm font-semibold text-gray-500 mb-2">Preferred Regions</p>
              <div className="flex flex-wrap gap-2">
                {prefs.regions.length > 0 ? (
                  prefs.regions.map((reg) => (
                    <span key={reg} className="bg-[#E99665]/10 text-[#1E3B34] px-3 py-1 rounded-lg text-sm font-medium">
                      {reg}
                    </span>
                  ))
                ) : (
                  <span className="text-gray-400 text-sm">None set</span>
                )}
              </div>
            </div>
          </div>
        </motion.div>

        {/* Saved Places */}
        <motion.div
          whileHover={{ y: -4 }}
          transition={{ duration: 0.3 }}
          className="bg-white p-6 rounded-3xl shadow-sm hover:shadow-md transition-shadow border border-gray-100"
        >
          <div className="flex items-center gap-2 mb-6 text-lg md:text-xl font-bold text-gray-900">
            <Bookmark className="text-[#E99665]" /> Saved Places
          </div>

          {savedPlaces.length === 0 ? (
            <div className="text-center py-8">
              <div className="text-4xl mb-3">🏝️</div>
              <p className="text-gray-400 text-sm">No saved places yet. Bookmark destinations you love!</p>
            </div>
          ) : (
            <div className="space-y-3 max-h-72 overflow-y-auto pr-1">
              <AnimatePresence>
                {savedPlaces.map((saved) => {
                  const place = saved.place_data ?? {};
                  const title = place.title ?? place.name ?? saved.place_id;
                  const location = place.location ?? (place.city ? `${place.city}${place.region ? ', ' + place.region : ''}` : '');
                  return (
                    <motion.div
                      key={saved.id ?? saved.place_id}
                      initial={{ opacity: 0, x: -10 }}
                      animate={{ opacity: 1, x: 0 }}
                      exit={{ opacity: 0, x: 10 }}
                      className="flex items-center gap-3 p-3 bg-gray-50 rounded-xl"
                    >
                      <PlaceArt city={place.city} category={place.category} iconSize={22} className="w-12 h-12 rounded-lg shrink-0" />
                      <div className="min-w-0">
                        <p className="font-semibold text-gray-800 text-sm truncate">{title}</p>
                        {location && <p className="text-xs text-gray-500 truncate">{location}</p>}
                      </div>
                    </motion.div>
                  );
                })}
              </AnimatePresence>
            </div>
          )}
        </motion.div>
      </div>
      <DeleteAccount />
      {editingPrefs && <OnboardingFlow initial={prefs} onClose={() => setEditingPrefs(false)} />}
    </motion.div>
  );
}
