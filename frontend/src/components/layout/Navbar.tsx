import React from 'react';
import { useTwin } from '../../context/TwinContext';
import { WifiOff, AlertTriangle, ShieldCheck } from 'lucide-react';

export const Navbar: React.FC = () => {
  const { state, isBackendConnected, streamMode, secondsSinceLastSync } = useTwin();

  const getStatusBadge = () => {
    if (!isBackendConnected || state.connection_status === 'OFFLINE') {
      return (
        <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-red-500/10 text-red-400 border border-red-500/30">
          <WifiOff className="w-3.5 h-3.5 mr-1.5 animate-pulse" />
          OFFLINE
        </span>
      );
    }
    if (state.connection_status === 'STALE' || secondsSinceLastSync > 30) {
      return (
        <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/30">
          <AlertTriangle className="w-3.5 h-3.5 mr-1.5 animate-bounce" />
          STALE ({secondsSinceLastSync}s)
        </span>
      );
    }
    return (
      <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
        <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping mr-2" />
        ONLINE
      </span>
    );
  };

  const getModeBadge = () => {
    switch (state.mode) {
      case 'AUTOMATIC':
        return 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30';
      case 'MANUAL':
        return 'bg-blue-500/10 text-blue-400 border-blue-500/30';
      case 'SIMULATION':
        return 'bg-amber-500/10 text-amber-400 border-amber-500/30 animate-pulse';
    }
  };

  return (
    <header className="min-h-16 border-b border-slate-800 bg-slate-900/90 backdrop-blur-md px-3 sm:px-6 py-2 flex items-center justify-between gap-2 sticky top-0 z-40">
      {/* Title & Branding */}
      <div className="flex items-center space-x-2.5 sm:space-x-3 min-w-0">
        <div className="w-8 h-8 sm:w-9 sm:h-9 rounded-xl bg-gradient-to-tr from-emerald-600 to-teal-400 flex items-center justify-center shadow-lg shadow-emerald-500/20 text-lg sm:text-xl shrink-0">
          🌱
        </div>
        <div className="min-w-0">
          <div className="flex items-center space-x-2">
            <h1 className="text-sm sm:text-base font-bold text-slate-100 tracking-wide font-mono truncate">
              SMART GREENHOUSE
            </h1>
            <span className="hidden sm:inline-block text-[10px] font-semibold bg-slate-800 text-slate-400 px-1.5 py-0.5 rounded border border-slate-700">
              TWIN V1.0
            </span>
          </div>
          <p className="text-[11px] sm:text-xs text-slate-400 font-mono">ID: {state.greenhouse_id}</p>
        </div>
      </div>

      {/* Right System Indicators */}
      <div className="flex items-center space-x-2 sm:space-x-4 shrink-0">
        {/* Sync freshness */}
        <div className="text-right hidden sm:block">
          <div className="text-xs font-mono text-slate-300">
            {streamMode === 'SSE'
              ? 'SSE Live Stream'
              : streamMode === 'POLLING'
              ? 'Polling Fallback'
              : 'Disconnected'}{' '}
            · {secondsSinceLastSync < 3 ? 'Just now' : `${secondsSinceLastSync}s ago`}
          </div>
          <div className="text-[10px] text-slate-500 font-mono">
            {new Date(state.last_sync).toLocaleTimeString()}
          </div>
        </div>

        {/* Operating Mode */}
        <span
          className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-mono font-semibold border ${getModeBadge()}`}
        >
          <ShieldCheck className="w-3.5 h-3.5 mr-1" />
          {state.mode}
        </span>

        {/* Connection Status Badge */}
        {getStatusBadge()}
      </div>
    </header>
  );
};
