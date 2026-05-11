import api from './axios';

// Called as: executeChaos(serviceId, { chaos_type, config, duration_seconds })
export const executeChaos = async (serviceId, payload) => {
  const { data } = await api.post(`/chaos/${serviceId}/execute`, payload);
  return data;
};

// Called as: cancelChaos(serviceId, eventId?) — eventId optional in UI
export const cancelChaos = async (serviceId, eventId) => {
  const { data } = await api.post(`/chaos/${serviceId}/cancel`, { event_id: eventId });
  return data;
};

export const getChaosHistory = async (serviceId) => {
  const { data } = await api.get(`/chaos/${serviceId}/history`);
  return data;
};

export const getActiveChaos = async (serviceId) => {
  const { data } = await api.get(`/chaos/${serviceId}/active`);
  return data;
};
