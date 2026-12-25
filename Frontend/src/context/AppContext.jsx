import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import * as api from '../api/wanderai';

const AppContext = createContext();

/**
 * Normalize a place object coming from the backend into the shape
 * that RecommendationCard and ItemDetailModal expect.
 *
 * Backend returns: { id, name, city, region, category, rating, cost, currency, description, latitude, longitude, tags, matchReasons }
 * Card expects:    { id, title, location, category, rating, price, currency, description, tags, matchReasons, isTopPick }
 */
function normalizePlaceItem(raw) {
  return {
    id: raw.id,
    title: raw.title ?? raw.name ?? 'Unknown Place',
    city: raw.city,
    type: raw.entity_type,
    location: raw.location ?? (raw.city ? `${raw.city}${raw.region ? ', ' + raw.region : ''}` : ''),
    category: raw.category ?? 'General',
    rating: raw.rating ?? null,
    price: raw.price ?? raw.cost ?? null,
    currency: raw.currency ?? 'INR',
    description: raw.description ?? '',
    latitude: raw.latitude,
    longitude: raw.longitude,
    tags: raw.tags ?? [raw.category].filter(Boolean),
    matchReasons: Array.isArray(raw.matchReasons) ? raw.matchReasons : [{ type: 'ai', text: 'Recommended for you' }],
    isTopPick: raw.isTopPick ?? false,
    // Keep original data so we can persist it in saved_places
    _raw: raw,
  };
}

/**
 * Build the unified profile object that all components read.
 * Merges UserRead + PreferenceRead into one flat shape.
 */
function buildProfile(user, prefs) {
  const hasPrefs =
    prefs &&
    (prefs.preferred_categories?.length > 0 ||
      prefs.preferred_locations?.length > 0 ||
      prefs.budget_max != null ||
      prefs.metadata?.home_city);

  return {
    // From UserRead
    id: user.id,
    name: user.name,
    email: user.email,
    // isColdStart = true means the onboarding wizard should show
    isColdStart: !hasPrefs,
    // Preferences in the shape components already use
    preferences: {
      categories: prefs?.preferred_categories ?? [],
      budget: prefs?.budget_max ?? prefs?.budget_min ?? 20000,
      regions: prefs?.preferred_locations ?? [],
      homeCity: prefs?.metadata?.home_city ?? '',
      // Keep full prefs available for the API layer
      _full: prefs,
    },
    // History is now tracked server-side; we keep lightweight client counts
    history: {
      likes: [],
      skips: [],
      saves: [],
      searches: [],
    },
  };
}

export const AppProvider = ({ children }) => {
  const [profile, setProfile] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [results, setResults] = useState([]);
  const [savedPlaces, setSavedPlaces] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);
  const [likedIds, setLikedIds] = useState([]);
  const [toastMessage, setToastMessage] = useState('');
  const [error, setError] = useState(null);

  // ── Session restore on page load ────────────────────────────────────────────
  useEffect(() => {
    const token = localStorage.getItem('accessToken');
    if (!token) {
      setLoading(false);
      return;
    }
    (async () => {
      try {
        const [user, prefs] = await Promise.all([api.getMe(), api.getPreferences()]);
        setProfile(buildProfile(user, prefs));
        await refreshSavedPlaces();
      } catch {
        // Token invalid/expired — clear it
        localStorage.removeItem('accessToken');
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  // ── Helpers ─────────────────────────────────────────────────────────────────
  const showToast = useCallback((message) => {
    setToastMessage(message);
    setTimeout(() => setToastMessage(''), 4000);
  }, []);

  const refreshSavedPlaces = useCallback(async () => {
    try {
      const saved = await api.getSavedPlaces();
      setSavedPlaces(saved);
    } catch {
      // Non-fatal
    }
  }, []);

  // ── Auth ────────────────────────────────────────────────────────────────────
  const handleLogin = useCallback(async (email, password) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.login(email, password);
      localStorage.setItem('accessToken', data.access_token);
      const prefs = await api.getPreferences();
      setProfile(buildProfile(data.user, prefs));
      await refreshSavedPlaces();
      return { success: true };
    } catch (err) {
      const msg = err.response?.data?.detail ?? 'Login failed. Please check your credentials.';
      setError(msg);
      return { success: false, error: msg };
    } finally {
      setLoading(false);
    }
  }, [refreshSavedPlaces]);

  const handleRegister = useCallback(async (name, email, password) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.register(name, email, password);
      localStorage.setItem('accessToken', data.access_token);
      const prefs = await api.getPreferences();
      setProfile(buildProfile(data.user, prefs));
      return { success: true };
    } catch (err) {
      const msg = err.response?.data?.detail ?? 'Registration failed.';
      setError(msg);
      return { success: false, error: msg };
    } finally {
      setLoading(false);
    }
  }, []);

  const handleGoogle = useCallback(async (credential, password) => {
    setError(null);
    try {
      const data = await api.signInWithGoogle(credential, password);
      localStorage.setItem('accessToken', data.access_token);
      const prefs = await api.getPreferences();
      setProfile(buildProfile(data.user, prefs));
      await refreshSavedPlaces();
      return { success: true };
    } catch (err) {
      const detail = err.response?.data?.detail;
      if (detail === 'password_required') return { success: false, needsPassword: true };
      return { success: false, error: typeof detail === 'string' ? detail : 'Google sign-in failed. Please try again.' };
    }
  }, [refreshSavedPlaces]);

  const handleDemo = useCallback(async () => {
    setError(null);
    try {
      const data = await api.startDemo();
      localStorage.setItem('accessToken', data.access_token);
      const prefs = await api.getPreferences();
      setSavedPlaces([]);
      setResults([]);
      setLikedIds([]);
      setProfile(buildProfile(data.user, prefs));
      return { success: true };
    } catch {
      return { success: false, error: 'The demo could not start. Please try again.' };
    }
  }, []);

  const handleLogout = useCallback(async () => {
    localStorage.removeItem('accessToken');
    setProfile(null);
    setSearchQuery('');
    setResults([]);
    setSavedPlaces([]);
    setLikedIds([]);
    setToastMessage('');
    setError(null);
  }, []);

  // ── Onboarding ──────────────────────────────────────────────────────────────
  const completeOnboarding = useCallback(async (onboardingPrefs) => {
    // onboardingPrefs from OnboardingFlow: { homeCity, categories, budget, regions }
    const payload = {
      preferred_categories: onboardingPrefs.categories ?? [],
      budget_min: 0,
      budget_max: onboardingPrefs.budget ?? 20000,
      preferred_travel_type: null,
      preferred_locations: onboardingPrefs.regions ?? [],
      interests: [],
      age_group: null,
      metadata: onboardingPrefs.homeCity ? { home_city: onboardingPrefs.homeCity } : {},
    };
    try {
      const prefs = await api.updatePreferences(payload);
      const user = await api.getMe();
      setProfile(buildProfile(user, prefs));
      // Fire initial recommendations after onboarding
      await performSearch('Discover', {});
      return true;
    } catch {
      showToast('Could not save preferences — please try again.');
      return false;
    }
  }, [showToast]);

  // ── Recommendations ─────────────────────────────────────────────────────────
  const performSearch = useCallback(async (query, filters = {}) => {
    const text = query === 'Discover' ? '' : query;
    setSearching(true);
    setSearchQuery(text);
    try {
      if (text) api.logInteraction('search', null, { query: text });
      const data = await api.getRecommendations(text || null, filters);
      setResults((data.recommendations ?? []).map(normalizePlaceItem));
    } catch {
      showToast('Could not load recommendations. Please try again.');
      setResults([]);
    } finally {
      setSearching(false);
    }
  }, [showToast]);

  // Records what the traveller did, then asks for suggestions again so the change is visible at once.
  const learnFrom = useCallback(async (type, itemId, message) => {
    await api.logInteraction(type, itemId);
    try {
      const data = await api.getRecommendations(searchQuery || null, {});
      setResults((data.recommendations ?? []).map(normalizePlaceItem));
      showToast(message);
    } catch {
      showToast('Could not refresh your suggestions');
    }
  }, [searchQuery, showToast]);

  // ── Interactions ─────────────────────────────────────────────────────────────
  const handleInteraction = useCallback(async (type, itemId, isPositive = true) => {
    const item = results.find((r) => r.id === itemId);

    if (type === 'feedback') {
      if (isPositive) {
        setLikedIds((prev) => [...prev, itemId]);
        await learnFrom('liked_place', itemId, `Suggestions updated: more like ${item?.title ?? 'this'}`);
      } else {
        await learnFrom('disliked_place', itemId, 'Skipped. You will not see this one again');
      }

    } else if (type === 'save') {
      // Optimistic: check if already saved
      const alreadySaved = savedPlaces.some((s) => s.place_id === itemId);
      if (alreadySaved) {
        // Unsave
        setSavedPlaces((prev) => prev.filter((s) => s.place_id !== itemId));
        try {
          await api.unsavePlace(itemId);
          showToast('Removed from saved places');
        } catch {
          // Rollback
          await refreshSavedPlaces();
          showToast('Could not remove saved place');
        }
      } else {
        // Save — include the full place data so it can be displayed later
        const placeData = item?._raw ?? item ?? {};
        setSavedPlaces((prev) => [...prev, { place_id: itemId, place_data: placeData }]);
        try {
          await api.savePlace(itemId, placeData);
          await learnFrom('saved_place', itemId, 'Saved, and your suggestions are updated');
        } catch {
          await refreshSavedPlaces();
          showToast('Could not save place');
        }
      }

    } else if (type === 'click') {
      api.logInteraction('clicked_recommendation', itemId);

    } else {
      api.logInteraction('viewed_place', itemId);
    }
  }, [results, savedPlaces, showToast, refreshSavedPlaces, learnFrom]);

  // ── Profile update ───────────────────────────────────────────────────────────
  const updateProfile = useCallback(async (name) => {
    try {
      const user = await api.updateMe(name);
      setProfile((prev) => ({ ...prev, name: user.name, email: user.email }));
      showToast('Profile updated');
      return { success: true };
    } catch (err) {
      const msg = err.response?.data?.detail ?? 'Could not update profile';
      showToast(msg);
      return { success: false, error: msg };
    }
  }, [showToast]);

  return (
    <AppContext.Provider
      value={{
        profile,
        loading,
        error,
        searchQuery,
        results,
        savedPlaces,
        searching,
        likedIds,
        handleDemo,
        handleGoogle,
        handleLogin,
        handleRegister,
        handleLogout,
        performSearch,
        handleInteraction,
        toastMessage,
        completeOnboarding,
        updateProfile,
        refreshSavedPlaces,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useAppContext = () => useContext(AppContext);
