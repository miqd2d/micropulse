import api from './axios';

// ── Register ──────────────────────────────────────────────────
// Called as: register({ full_name, email, password })
export const register = async ({ full_name, email, password }) => {
  const { data } = await api.post('/auth/register', { full_name, email, password });
  return { data };
};

// ── Login ─────────────────────────────────────────────────────
// Called as: login({ email, password })
export const login = async ({ email, password }) => {
  const form = new URLSearchParams();
  form.append('username', email);   // OAuth2 form field name
  form.append('password', password);
  const { data } = await api.post('/auth/login', form, {
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  });
  return { data };
};

// ── Profile ───────────────────────────────────────────────────
export const getMe = async () => {
  const { data } = await api.get('/auth/me');
  return data;
};

export const updateMe = async (payload) => {
  const { data } = await api.put('/auth/me', payload);
  return data;
};

export const changePassword = async (oldPassword, newPassword) => {
  const { data } = await api.put('/auth/change-password', {
    old_password: oldPassword,
    new_password: newPassword,
  });
  return data;
};

export const deleteAccount = async () => {
  const { data } = await api.delete('/auth/me');
  return data;
};
