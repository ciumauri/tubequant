'use client';

import React, { createContext, useContext, useReducer, useCallback, ReactNode } from 'react';
import { ChannelResult } from '@/lib/api/discovery';
import { Channel } from '@/lib/api/channels';

interface DiscoveryState {
  // Estado da busca
  searchQuery: string;
  results: ChannelResult[];
  loading: boolean;
  error: string | null;
  
  // Estado dos canais rastreados
  trackedChannels: Set<string>;
  trackedChannelsData: Channel[];
  
  // Estado de loading por canal
  trackingLoading: string | null;
  analysisLoading: string | null;
  
  // Cache da última consulta
  lastSearchQuery: string;
  lastSearchParams: any;
  cachedResults: ChannelResult[];
  usingCache: boolean;
}

type DiscoveryAction =
  | { type: 'SET_SEARCH_QUERY'; payload: string }
  | { type: 'SET_RESULTS'; payload: ChannelResult[] }
  | { type: 'SET_LOADING'; payload: boolean }
  | { type: 'SET_ERROR'; payload: string | null }
  | { type: 'SET_TRACKED_CHANNELS'; payload: Channel[] }
  | { type: 'ADD_TRACKED_CHANNEL'; payload: string }
  | { type: 'SET_TRACKING_LOADING'; payload: string | null }
  | { type: 'SET_ANALYSIS_LOADING'; payload: string | null }
  | { type: 'SET_CACHE'; payload: { query: string; params: any; results: ChannelResult[] } }
  | { type: 'SET_USING_CACHE'; payload: boolean }
  | { type: 'CLEAR_CACHE' };

const initialState: DiscoveryState = {
  searchQuery: '',
  results: [],
  loading: false,
  error: null,
  trackedChannels: new Set(),
  trackedChannelsData: [],
  trackingLoading: null,
  analysisLoading: null,
  lastSearchQuery: '',
  lastSearchParams: null,
  cachedResults: [],
  usingCache: false,
};

function discoveryReducer(state: DiscoveryState, action: DiscoveryAction): DiscoveryState {
  switch (action.type) {
    case 'SET_SEARCH_QUERY':
      return { ...state, searchQuery: action.payload };
    
    case 'SET_RESULTS':
      return { ...state, results: action.payload };
    
    case 'SET_LOADING':
      return { ...state, loading: action.payload };
    
    case 'SET_ERROR':
      return { ...state, error: action.payload };
    
    case 'SET_TRACKED_CHANNELS':
      const channelIds = new Set(action.payload.map(ch => ch.id));
      return { 
        ...state, 
        trackedChannels: channelIds,
        trackedChannelsData: action.payload 
      };
    
    case 'ADD_TRACKED_CHANNEL':
      const newTrackedChannels = new Set(state.trackedChannels);
      newTrackedChannels.add(action.payload);
      return { ...state, trackedChannels: newTrackedChannels };
    
    case 'SET_TRACKING_LOADING':
      return { ...state, trackingLoading: action.payload };
    
    case 'SET_ANALYSIS_LOADING':
      return { ...state, analysisLoading: action.payload };
    
    case 'SET_CACHE':
      return {
        ...state,
        lastSearchQuery: action.payload.query,
        lastSearchParams: action.payload.params,
        cachedResults: action.payload.results,
      };
    
    case 'SET_USING_CACHE':
      return { ...state, usingCache: action.payload };
    
    case 'CLEAR_CACHE':
      return {
        ...state,
        lastSearchQuery: '',
        lastSearchParams: null,
        cachedResults: [],
        usingCache: false,
      };
    
    default:
      return state;
  }
}

interface DiscoveryContextType {
  state: DiscoveryState;
  dispatch: React.Dispatch<DiscoveryAction>;
  
  // Actions helpers
  setSearchQuery: (query: string) => void;
  setResults: (results: ChannelResult[]) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  setTrackedChannels: (channels: Channel[]) => void;
  addTrackedChannel: (channelId: string) => void;
  setTrackingLoading: (channelId: string | null) => void;
  setAnalysisLoading: (channelId: string | null) => void;
  setCache: (query: string, params: any, results: ChannelResult[]) => void;
  setUsingCache: (using: boolean) => void;
  clearCache: () => void;
  
  // Getters
  isChannelTracked: (channelId: string) => boolean;
  isCached: (query: string, params: any) => boolean;
}

const DiscoveryContext = createContext<DiscoveryContextType | undefined>(undefined);

export function DiscoveryProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(discoveryReducer, initialState);

  const setSearchQuery = useCallback((query: string) => {
    dispatch({ type: 'SET_SEARCH_QUERY', payload: query });
  }, []);

  const setResults = useCallback((results: ChannelResult[]) => {
    dispatch({ type: 'SET_RESULTS', payload: results });
  }, []);

  const setLoading = useCallback((loading: boolean) => {
    dispatch({ type: 'SET_LOADING', payload: loading });
  }, []);

  const setError = useCallback((error: string | null) => {
    dispatch({ type: 'SET_ERROR', payload: error });
  }, []);

  const setTrackedChannels = useCallback((channels: Channel[]) => {
    dispatch({ type: 'SET_TRACKED_CHANNELS', payload: channels });
  }, []);

  const addTrackedChannel = useCallback((channelId: string) => {
    dispatch({ type: 'ADD_TRACKED_CHANNEL', payload: channelId });
  }, []);

  const setTrackingLoading = useCallback((channelId: string | null) => {
    dispatch({ type: 'SET_TRACKING_LOADING', payload: channelId });
  }, []);

  const setAnalysisLoading = useCallback((channelId: string | null) => {
    dispatch({ type: 'SET_ANALYSIS_LOADING', payload: channelId });
  }, []);

  const setCache = useCallback((query: string, params: any, results: ChannelResult[]) => {
    dispatch({ type: 'SET_CACHE', payload: { query, params, results } });
  }, []);

  const setUsingCache = useCallback((using: boolean) => {
    dispatch({ type: 'SET_USING_CACHE', payload: using });
  }, []);

  const clearCache = useCallback(() => {
    dispatch({ type: 'CLEAR_CACHE' });
  }, []);

  const isChannelTracked = useCallback((channelId: string): boolean => {
    return state.trackedChannels.has(channelId);
  }, [state.trackedChannels]);

  const isCached = useCallback((query: string, params: any): boolean => {
    return state.lastSearchQuery === query && 
           JSON.stringify(state.lastSearchParams) === JSON.stringify(params);
  }, [state.lastSearchQuery, state.lastSearchParams]);

  const value: DiscoveryContextType = {
    state,
    dispatch,
    setSearchQuery,
    setResults,
    setLoading,
    setError,
    setTrackedChannels,
    addTrackedChannel,
    setTrackingLoading,
    setAnalysisLoading,
    setCache,
    setUsingCache,
    clearCache,
    isChannelTracked,
    isCached,
  };

  return (
    <DiscoveryContext.Provider value={value}>
      {children}
    </DiscoveryContext.Provider>
  );
}

export function useDiscovery() {
  const context = useContext(DiscoveryContext);
  if (context === undefined) {
    throw new Error('useDiscovery must be used within a DiscoveryProvider');
  }
  return context;
}
