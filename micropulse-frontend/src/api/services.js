import api from './axios';

// ── CRUD ──────────────────────────────────────────────────────

export const getServices = async () => {
  const { data } = await api.get('/services');
  return data;
};

// Alias used by DashboardPage
export const listServices = async () => {
  const { data } = await api.get('/services');
  return { data };
};

export const getService = async (serviceId) => {
  const { data } = await api.get(`/services/${serviceId}`);
  return { data };
};

export const createService = async (payload) => {
  const { data } = await api.post('/services', payload);
  return { data };
};

export const updateService = async (serviceId, payload) => {
  const { data } = await api.put(`/services/${serviceId}`, payload);
  return data;
};

export const deleteService = async (serviceId) => {
  const { data } = await api.delete(`/services/${serviceId}`);
  return data;
};

export const regenerateApiKey = async (serviceId) => {
  const { data } = await api.post(`/services/${serviceId}/regenerate-key`);
  return { data };
};

// Alias used by ServiceDetailPage
export const regenerateKey = regenerateApiKey;

// ── Stats & History ───────────────────────────────────────────

export const getServiceStats = async (serviceId) => {
  const { data } = await api.get(`/services/${serviceId}/stats`);
  return { data };
};

// Alias used by ServiceDetailPage
export const getStats = getServiceStats;

export const getServiceHeartbeats = async (serviceId, limit = 100, offset = 0) => {
  const { data } = await api.get(`/services/${serviceId}/heartbeats`, { params: { limit, offset } });
  return data;
};

// ── SDK Download ──────────────────────────────────────────────

export const downloadPythonSDK = async (serviceId) => {
  const response = await api.get(`/sdk/${serviceId}/python`, { responseType: 'blob' });
  const url  = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href  = url;
  link.setAttribute('download', 'micropulse_sdk.py');
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
};

export const downloadNodeSDK = async (serviceId) => {
  const response = await api.get(`/sdk/${serviceId}/nodejs`, { responseType: 'blob' });
  const url  = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href  = url;
  link.setAttribute('download', 'micropulse_sdk.js');
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
};

// Unified download used by SDKModal
export const downloadSDK = async (serviceId, lang) => {
  if (lang === 'nodejs') return downloadNodeSDK(serviceId);
  return downloadPythonSDK(serviceId);
};

export const getSDKSnippet = async (serviceId) => {
  const { data } = await api.get(`/sdk/${serviceId}/snippet`);
  return data;
};
