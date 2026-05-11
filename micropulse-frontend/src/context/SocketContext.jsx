import { createContext, useContext, useEffect, useRef, useState, useCallback } from 'react';
import { io } from 'socket.io-client';
import { useAuth } from './AuthContext';

const SocketContext = createContext(null);

export function SocketProvider({ children }) {
  const { user }                            = useAuth();
  const socketRef                           = useRef(null);
  const [isConnected, setIsConnected]       = useState(false);
  const [lastHeartbeat, setLastHeartbeat]   = useState(null);
  const [activeChaosEvents, setActiveChaos] = useState({});

  useEffect(() => {
    if (!user) {
      if (socketRef.current) {
        socketRef.current.disconnect();
        socketRef.current = null;
      }
      return;
    }

    // ✅ Fixed: use 'token' (matches what AuthContext stores)
    const token = localStorage.getItem('token');
    if (!token) return;

    const socket = io('http://localhost:8000', {
      path: '/ws/socket.io',
      transports: ['websocket', 'polling'],
      auth: { token },
      reconnection: true,
      reconnectionAttempts: 5,
      reconnectionDelay: 2000,
    });

    socket.on('connect', () => {
      console.log('✅ Socket connected:', socket.id);
      setIsConnected(true);
    });

    socket.on('disconnect', (reason) => {
      console.log('❌ Socket disconnected:', reason);
      setIsConnected(false);
    });

    socket.on('connect_error', (err) => {
      console.error('Socket connection error:', err.message);
      setIsConnected(false);
    });

    socket.on('heartbeat_update', (data) => {
      setLastHeartbeat(data);
    });

    socket.on('service_down', (data) => {
      console.warn('Service down:', data);
    });

    socket.on('chaos_started', (data) => {
      setActiveChaos((prev) => ({ ...prev, [data.service_id]: data }));
    });

    socket.on('chaos_progress', (data) => {
      setActiveChaos((prev) => ({
        ...prev,
        [data.service_id]: { ...prev[data.service_id], ...data },
      }));
    });

    socket.on('chaos_completed', (data) => {
      setActiveChaos((prev) => {
        const updated = { ...prev };
        delete updated[data.service_id];
        return updated;
      });
    });

    socketRef.current = socket;

    return () => {
      socket.disconnect();
      socketRef.current = null;
    };
  }, [user]);

  const subscribeService = useCallback((serviceId) => {
    if (socketRef.current && serviceId) {
      socketRef.current.emit('subscribe_service', { service_id: serviceId });
    }
  }, []);

  const unsubscribeService = useCallback((serviceId) => {
    if (socketRef.current && serviceId) {
      socketRef.current.emit('unsubscribe_service', { service_id: serviceId });
    }
  }, []);

  return (
    <SocketContext.Provider
      value={{
        socket: socketRef.current,
        isConnected,
        lastHeartbeat,
        activeChaosEvents,
        subscribeService,
        unsubscribeService,
      }}
    >
      {children}
    </SocketContext.Provider>
  );
}

export const useSocket = () => useContext(SocketContext);
