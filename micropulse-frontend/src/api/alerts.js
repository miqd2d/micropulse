import api from './axios';

export const getAllAlerts = async () => {
  const { data } = await api.get('/alerts');
  return data;
};

export const getServiceAlerts = async (serviceId) => {
  const { data } = await api.get(`/alerts/service/${serviceId}`);
  return data;
};

export const resolveAlert = async (alertId) => {
  const { data } = await api.put(`/alerts/${alertId}/resolve`);
  return data;
};
