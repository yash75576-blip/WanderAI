/**
 * wanderai.js
 * All WanderAI API calls go through here — one thin wrapper around client.js.
 * Components and AppContext import from this file, never from client.js directly.
 */
import client from './client';

// ─── Auth ────────────────────────────────────────────────────────────────────

export const register = (name, email, password) =>
  client.post('/auth/register', { name, email, password }).then((r) => r.data);

export const login = (email, password) =>
  client.post('/auth/login', { email, password }).then((r) => r.data);

/** The public Google client ID, or null when Google sign-in is not set up. */
export const getGoogleClientId = () =>
  client.get('/auth/google').then((r) => r.data.client_id);

/** `password` is only needed once, to connect Google to an existing email account. */
export const signInWithGoogle = (credential, password = null) =>
  client.post('/auth/google', { credential, password }).then((r) => r.data);

export const startDemo = () =>
  client.post('/auth/demo').then((r) => r.data);

export const getMe = () =>
  client.get('/auth/me').then((r) => r.data);

// ─── Users ───────────────────────────────────────────────────────────────────

export const updateMe = (name) =>
  client.put('/users/me', { name }).then((r) => r.data);

/** Deletes the account and everything stored with it. */
export const deleteMe = () => client.delete('/users/me');

// ─── Preferences ─────────────────────────────────────────────────────────────

export const getPreferences = () =>
  client.get('/preferences').then((r) => r.data);

/**
 * @param {Object} prefs  Shape must match PreferenceUpsert:
 *   preferred_categories, budget_min, budget_max,
 *   preferred_travel_type, preferred_locations, interests, age_group, metadata
 */
export const updatePreferences = (prefs) =>
  client.put('/preferences', prefs).then((r) => r.data);

// ─── Recommendations ─────────────────────────────────────────────────────────

/**
 * @param {string|null} query  Natural-language query
 * @param {Object}      filters  e.g. { category: 'Adventure' }
 * @param {Object}      context  Extra context for ML service
 */
export const getRecommendations = (query = null, filters = {}, context = {}) =>
  client.post('/recommendations', { query, filters, context }).then((r) => r.data);

// ─── Cities and trip plans ───────────────────────────────────────────────────

export const getCities = () =>
  client.get('/cities').then((r) => r.data);

/** What guests of one hotel praise and complain about, with their own words. */
export const getHotelReviews = (hotelId) =>
  client.get(`/hotels/${hotelId}/reviews`).then((r) => r.data);

/** The trained model's most likely destinations for a home city and visited city ids. */
export const getLikelyCities = (home, visited = []) => {
  const params = new URLSearchParams(visited.map((id) => ['visited', id]));
  if (home) params.set('home', home);
  return client.get(`/cities/likely?${params}`).then((r) => r.data);
};

/** @param {Object} trip  city_id, start_date, days, pace, travellers, budget, exclude */
/** Turns one sentence into trip details. Missing parts come back as null. */
export const readTrip = (text, today) =>
  client.post('/plans/read', { text, today }).then((r) => r.data);

export const planTrip = (trip) =>
  client.post('/plans', trip).then((r) => r.data);

/** Changes part of a plan. `what` is { text } or { replace: the id of one stop }. */
export const editPlan = (plan, what, today) =>
  client.post('/plans/edit', {
    ...what, today, request: plan.request, hotel_id: plan.hotel?.id ?? null, days: plan.days.map((d) => d.stops.map((s) => s.place.id)),
  }).then((r) => r.data);

// ─── Saved trips ──────────────────────────────────────────────────────────────

export const getTrips = () => client.get('/trips').then((r) => r.data);
export const getTrip = (id) => client.get(`/trips/${encodeURIComponent(id)}`).then((r) => r.data);
export const saveTrip = (trip) => client.post('/trips', trip).then((r) => r.data);
export const changeTrip = (id, trip) => client.patch(`/trips/${id}`, trip).then((r) => r.data);
export const deleteTrip = (id) => client.delete(`/trips/${id}`);
export const shareTrip = (id) => client.post(`/trips/${id}/share`).then((r) => r.data);
export const stopSharing = (id) => client.delete(`/trips/${id}/share`).then((r) => r.data);
export const getSharedTrip = (token) => client.get(`/shared/${encodeURIComponent(token)}`).then((r) => r.data);

// ─── Evaluation ───────────────────────────────────────────────────────────────

export const getEvaluation = () =>
  client.get('/evaluation').then((r) => r.data);

// ─── Interactions ─────────────────────────────────────────────────────────────

/**
 * @param {'viewed_place'|'liked_place'|'disliked_place'|'saved_place'|'clicked_recommendation'|'search'} type
 * @param {string|null} placeId
 * @param {Object}      metadata
 */
export const logInteraction = (type, placeId = null, metadata = {}) =>
  client
    .post('/interactions', { interaction_type: type, place_id: placeId, metadata })
    .then((r) => r.data)
    .catch(() => null); // fire-and-forget; don't break the UI on failure

// ─── Saved Places ─────────────────────────────────────────────────────────────

export const getSavedPlaces = () =>
  client.get('/saved-places').then((r) => r.data);

/**
 * @param {string} placeId   Unique identifier for the place
 * @param {Object} placeData Full place object to persist (so we can display it later)
 */
export const savePlace = (placeId, placeData = {}) =>
  client.post('/saved-places', { place_id: placeId, place_data: placeData }).then((r) => r.data);

export const unsavePlace = (placeId) =>
  client.delete(`/saved-places/${placeId}`).then((r) => r.data);
