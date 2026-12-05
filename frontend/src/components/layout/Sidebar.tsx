import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Box,
  LineChart,
  BrainCircuit,
  Sliders,
  FlaskConical,
  Bell,
} from 'lucide-react';
import { useTwin } from '../../context/TwinContext';

export const Sidebar: React.FC = () => {
  const { state } = useTwin();
  const activeAlertsCount = state.active_alerts.filter((a) => a.status === 'ACTIVE').length;

  const navItems = [
    { name: 'Overview', to: '/', icon: LayoutDashboard },
    { name: 'Digital Twin', to: '/twin', icon: Box },
    { name: 'Analytics', to: '/analytics', icon: LineChart },
    { name: 'AI Predictions', to: '/predictions', icon: BrainCircuit },
    { name: 'Equipment Control', to: '/control', icon: Sliders },
    { name: 'Simulation Lab', to: '/simulation', icon: FlaskConical },
    {
      name: 'Alert Center',
      to: '/alerts',
      icon: Bell,
      badge: activeAlertsCount > 0 ? activeAlertsCount : null,
    },
  ];

  return (
    <aside className="w-full md:w-64 border-b md:border-b-0 md:border-r border-slate-800 bg-slate-900/60 p-3 md:p-4 flex flex-col justify-between shrink-0">
      <nav className="flex md:flex-col gap-1.5 overflow-x-auto md:overflow-visible pb-1 md:pb-0">
        <div className="hidden md:block text-[10px] font-mono uppercase text-slate-500 font-semibold px-3 mb-2 tracking-wider">
          System Views
        </div>
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            className={({ isActive }) =>
              `flex items-center justify-between px-3 py-2 md:py-2.5 rounded-xl text-xs md:text-sm font-medium whitespace-nowrap transition-all duration-200 ${
                isActive
                  ? 'bg-emerald-500/15 text-emerald-400 font-semibold border border-emerald-500/30 shadow-sm shadow-emerald-500/10'
                  : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60'
              }`
            }
          >
            <div className="flex items-center space-x-2.5 md:space-x-3">
              <item.icon className="w-4 h-4 shrink-0" />
              <span>{item.name}</span>
            </div>
            {item.badge !== null && (
              <span className="ml-2 bg-red-500/20 text-red-400 border border-red-500/30 text-[11px] font-mono px-2 py-0.5 rounded-full font-bold">
                {item.badge}
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      {/* Edge Microcontroller Card */}
      <div className="hidden md:block bg-slate-950/70 rounded-xl p-3 border border-slate-800/80 text-xs font-mono space-y-1.5">
        <div className="text-slate-500 font-semibold flex items-center justify-between">
          <span>EDGE NODE</span>
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
        </div>
        <div className="text-slate-300">ESP32 DevKit v1</div>
        <div className="text-[11px] text-slate-500">Transport: Firebase RTDB</div>
        <div className="text-[11px] text-slate-500">WiFi: Wokwi-GUEST</div>
      </div>
    </aside>
  );
};
