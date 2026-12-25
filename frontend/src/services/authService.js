import api, { USE_MOCK_API, setAccessToken, clearAccessToken } from './api';

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// In-memory mock user store for development when VITE_USE_MOCK_API=true
let mockUsers = [
  {
    id: 'USR-001',
    name: 'Alex Morgan',
    email: 'demo@clausewise.ai',
    password: 'Password123!',
    created_at: '2026-12-01T10:00:00.000Z',
  },
];

let currentMockUser = null;

/**
 * Registers a new user account.
 * Endpoint: POST /auth/register
 * Payload matches docs/API_CONTRACT.md: { name, email, password }
 */
export async function registerUser({ name, email, password }) {
  if (USE_MOCK_API) {
    await delay(650);
    const exists = mockUsers.some(
      (u) => u.email.toLowerCase() === email.trim().toLowerCase()
    );
    if (exists) {
      throw {
        isNormalized: true,
        status: 409,
        message: 'An account with this email address already exists.',
      };
    }

    const newUser = {
      id: `USR-${Math.floor(100 + Math.random() * 900)}`,
      name: name.trim(),
      email: email.trim().toLowerCase(),
      password,
      created_at: new Date().toISOString(),
    };
    mockUsers.push(newUser);

    return {
      user: { id: newUser.id, name: newUser.name, email: newUser.email },
      message: 'Account created successfully. Please sign in to continue.',
    };
  }

  const response = await api.post('/auth/register', {
    name: name.trim(),
    email: email.trim(),
    password,
  });
  return response.data;
}

/**
 * Authenticates a user.
 * Endpoint: POST /auth/login
 * Response matches docs/API_CONTRACT.md: { access_token, token_type }
 *
 * Security: Tokens are stored ONLY in memory via setAccessToken().
 * If the backend uses HttpOnly secure cookies, withCredentials sends them automatically.
 */
export async function loginUser({ email, password }) {
  if (USE_MOCK_API) {
    await delay(600);
    const matched = mockUsers.find(
      (u) => u.email.toLowerCase() === email.trim().toLowerCase()
    );

    if (!matched || matched.password !== password) {
      // Also allow demo hint credentials clearly documented on the Login screen
      throw {
        isNormalized: true,
        status: 401,
        message: 'Invalid email or password. Try demo@clausewise.ai / Password123! in preview mode.',
      };
    }

    const safeUser = {
      id: matched.id,
      name: matched.name,
      email: matched.email,
      created_at: matched.created_at,
    };
    currentMockUser = safeUser;
    setAccessToken(`mock-jwt-session-${Date.now()}`);

    return {
      access_token: 'mock-session-in-memory',
      token_type: 'bearer',
      user: safeUser,
    };
  }

  const response = await api.post('/auth/login', {
    email: email.trim(),
    password,
  });

  if (response.data?.access_token) {
    setAccessToken(response.data.access_token);
  }

  return response.data;
}

/**
 * Clears session locally and notifies backend logout endpoint if available.
 */
export async function logoutUser() {
  clearAccessToken();

  if (USE_MOCK_API) {
    currentMockUser = null;
    await delay(150);
    return { message: 'Signed out.' };
  }

  try {
    await api.post('/auth/logout');
  } catch {
    // Backend may use stateless JWT without a dedicated logout route
  }
  return { message: 'Signed out.' };
}

/**
 * Checks if an active mock session exists (in-memory only).
 */
export function getCurrentMockUser() {
  return currentMockUser;
}

/**
 * PATCH /auth/language — persist user's preferred UI & AI language in MongoDB.
 */
export async function updateUserLanguage(preferredLanguage) {
  if (USE_MOCK_API) {
    if (currentMockUser) {
      currentMockUser = { ...currentMockUser, preferred_language: preferredLanguage };
    }
    return { ...(currentMockUser || {}), preferred_language: preferredLanguage };
  }
  const response = await api.patch('/auth/language', {
    preferred_language: preferredLanguage,
  });
  return response.data;
}
