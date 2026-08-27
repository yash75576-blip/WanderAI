// mock.js
// Mock API layer for the hybrid recommendation engine demo.

// Initial mock data catalog (travel/experiences)
const items = [
  {
    id: 't1',
    title: 'Peaceful Beach Villa Retreat',
    location: 'Goa, India',
    price: 12000,
    rating: 4.8,
    category: 'Relaxation',
    image: 'https://images.unsplash.com/photo-1590523265585-243f139fb28c?q=80&w=600&auto=format&fit=crop',
    tags: ['Beach', 'Quiet', 'Luxury'],
    description: 'A serene villa just steps away from a private beach, perfect for unwinding.',
    matchReasons: [
      { type: 'semantic', text: 'Matches "peaceful beach trip"' },
      { type: 'budget', text: 'Under your ₹15,000 budget' }
    ],
    isTopPick: true
  },
  {
    id: 't2',
    title: 'Mountain View Homestay',
    location: 'Manali, India',
    price: 8500,
    rating: 4.6,
    category: 'Adventure',
    image: 'https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?q=80&w=600&auto=format&fit=crop',
    tags: ['Mountains', 'Trekking', 'Cozy'],
    description: 'Wake up to the majestic Himalayas. Great base for local trekking.',
    matchReasons: [
      { type: 'preference', text: 'You liked similar mountain trips' }
    ],
    isTopPick: false
  },
  {
    id: 't3',
    title: 'Heritage City Tour & Stay',
    location: 'Jaipur, India',
    price: 14500,
    rating: 4.9,
    category: 'Culture',
    image: 'https://images.unsplash.com/photo-1477587458883-47145ed94245?q=80&w=600&auto=format&fit=crop',
    tags: ['History', 'Palaces', 'Food'],
    description: 'Experience the royal heritage of Rajasthan with guided tours and luxury stay.',
    matchReasons: [
      { type: 'popular', text: 'Highly rated in Culture category' }
    ],
    isTopPick: false
  },
  {
    id: 't4',
    title: 'Backwaters Houseboat Experience',
    location: 'Kerala, India',
    price: 18000, // Slightly over 15k to test filtering
    rating: 4.7,
    category: 'Relaxation',
    image: 'https://images.unsplash.com/photo-1602216056096-3b40cc0c9944?q=80&w=600&auto=format&fit=crop',
    tags: ['Nature', 'Water', 'Romantic'],
    description: 'Cruise through the serene backwaters of Kerala on a traditional houseboat.',
    matchReasons: [
      { type: 'semantic', text: 'Matches your interest in peaceful trips' }
    ],
    isTopPick: true
  },
  {
    id: 't5',
    title: 'Desert Safari & Camping',
    location: 'Jaisalmer, India',
    price: 9000,
    rating: 4.5,
    category: 'Adventure',
    image: 'https://images.unsplash.com/photo-1542401886-65d6c61db217?q=80&w=600&auto=format&fit=crop',
    tags: ['Desert', 'Safari', 'Stargazing'],
    description: 'Camp under the stars after a thrilling dune bashing experience.',
    matchReasons: [
      { type: 'preference', text: 'You recently viewed Adventure trips' }
    ],
    isTopPick: false
  },
  {
    id: 't6',
    title: 'Yoga & Wellness Retreat',
    location: 'Rishikesh, India',
    price: 11000,
    rating: 4.9,
    category: 'Wellness',
    image: 'https://images.unsplash.com/photo-1544367567-0f2fcb009e0b?q=80&w=600&auto=format&fit=crop',
    tags: ['Yoga', 'Spiritual', 'Healthy'],
    description: 'Rejuvenate your mind and body at the yoga capital of the world.',
    matchReasons: [
      { type: 'semantic', text: 'Matches "peaceful"' },
      { type: 'budget', text: 'Well within budget' }
    ],
    isTopPick: true
  }
];

// Mock database for session and user profile
const usersDb = {
  'old@user.com': {
    preferences: {
      categories: ['Relaxation', 'Culture'],
      budget: 15000,
      regions: ['Goa', 'Kerala']
    },
    history: {
      likes: ['t1', 't4'],
      saves: ['t3'],
      skips: ['t5'],
      searches: ['peaceful beach', 'heritage']
    },
    isColdStart: false
  }
};

let currentUserEmail = null;

const delay = (ms) => new Promise(resolve => setTimeout(resolve, ms));

const getCurrentUser = () => {
  if (!currentUserEmail) return null;
  return usersDb[currentUserEmail];
};

const getProfilePayload = () => {
  const profile = getCurrentUser();
  return profile ? { ...profile, email: currentUserEmail } : null;
};

// --- MOCK API ENDPOINTS ---

export const api = {
  /**
   * POST /api/login
   * Login with email and create cold-start profile if new
   */
  login: async (email) => {
    await delay(500);
    if (!usersDb[email]) {
      usersDb[email] = {
        preferences: { categories: [], budget: 20000, regions: [] },
        history: { likes: [], saves: [], skips: [], searches: [] },
        isColdStart: true
      };
    }
    currentUserEmail = email;
    return { success: true, profile: getProfilePayload() };
  },

  /**
   * POST /api/search
   * Returns ranked recommendations based on query and filters.
   */
  search: async (query, filters) => {
    await delay(600); // simulate network
    const userProfile = getCurrentUser();
    if (userProfile && query !== 'Discover') {
      userProfile.history.searches.push(query);
    }
    
    let results = [...items];
    
    if (filters?.budget) {
      results = results.filter(item => item.price <= filters.budget);
    }
    if (filters?.category && filters.category !== 'All') {
      results = results.filter(item => item.category === filters.category);
    }
    
    // Simulate simple ranking by pulling "liked" categories higher
    if (userProfile && userProfile.history.likes.length > 0) {
      const likedCategories = userProfile.history.likes.map(id => items.find(i => i.id === id)?.category);
      results.sort((a, b) => {
        const aLiked = likedCategories.includes(a.category) ? 1 : 0;
        const bLiked = likedCategories.includes(b.category) ? 1 : 0;
        return bLiked - aLiked; // Descending
      });
    }

    return { results };
  },

  /**
   * POST /api/events
   * Log clicks, saves, skips
   */
  logEvent: async (type, itemId) => {
    await delay(200);
    const userProfile = getCurrentUser();
    if (!userProfile) return { success: false };

    const historyKey = type === 'save' ? 'saves' : type;
    if (!userProfile.history[historyKey]) userProfile.history[historyKey] = [];
    if (!userProfile.history[historyKey].includes(itemId)) {
      userProfile.history[historyKey].push(itemId);
    }
    return { success: true };
  },

  /**
   * POST /api/feedback
   * Explicit like/dislike
   */
  submitFeedback: async (itemId, isPositive) => {
    await delay(300);
    const userProfile = getCurrentUser();
    if (!userProfile) return { success: false };

    if (isPositive) {
      if (!userProfile.history.likes.includes(itemId)) {
        userProfile.history.likes.push(itemId);
      }
      userProfile.history.skips = userProfile.history.skips.filter(id => id !== itemId);
    } else {
      if (!userProfile.history.skips.includes(itemId)) {
        userProfile.history.skips.push(itemId);
      }
      userProfile.history.likes = userProfile.history.likes.filter(id => id !== itemId);
    }
    return { success: true };
  },

  /**
   * GET /api/profile
   * Get user preference profile
   */
  getProfile: async () => {
    await delay(300);
    return getProfilePayload();
  },

  /**
   * POST /api/session
   * Update session state (used for onboarding cold-start)
   */
  updateSession: async (data) => {
    await delay(400);
    const userProfile = getCurrentUser();
    if (!userProfile) return { success: false };

    userProfile.preferences = { ...userProfile.preferences, ...data.preferences };
    userProfile.isColdStart = false;
    return { success: true, profile: getProfilePayload() };
  },

  /**
   * POST /api/logout
   * Clear the current mock session.
   */
  logout: async () => {
    await delay(150);
    currentUserEmail = null;
    return { success: true };
  },

  /**
   * GET /api/evaluation
   * Returns NDCG/Precision metrics report
   */
  getEvaluation: async () => {
    await delay(500);
    return {
      metrics: [
        { model: 'Semantic-only', ndcg: 0.65, precision: 0.60 },
        { model: 'Hybrid', ndcg: 0.78, precision: 0.75 },
        { model: 'Hybrid+Personalized', ndcg: 0.92, precision: 0.88 },
      ]
    };
  }
};
