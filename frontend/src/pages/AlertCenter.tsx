import React, { useState } from 'react';
import { useTwin } from '../context/TwinContext';
import { AlertItem } from '../types/greenhouse';
import { CheckCircle2, Check } from 'lucide-react';

export const AlertCenter: React.FC = () => {
  const { state, acknowledgeAlert } = useTwin();
  const [filter, setFilter] = useState<'ALL' | 'ACTIVE' | 'RESOLVED'>('ALL');

  // Realistic sample history combined with live alerts
  const sampleAlerts: AlertItem[] = [
    {
      alert_id: 'ALT_1731580100',
      type: 'TEMP_HIGH',
      severity: 'WARNING',
      sensor: 'DHT22',
      description: 'Air temperature reached 36.4°C exceeding temp_open threshold (35.0°C). Louver open command issued.',
      created_at: new Date(Date.now() - 1000 * 60 * 18).toISOString(),
      resolved_at: new Date(Date.now() - 1000 * 60 * 6).toISOString(),
      status: 'RESOLVED',
    },
    {
      alert_id: 'ALT_1731575400',
      type: 'SOIL_DRY',
      severity: 'INFO',
      sensor: 'Potentiometer_Soil',
      description: 'Soil moisture dropped to 24.2% (Threshold: 25.0%). Irrigation advised.',
      created_at: new Date(Date.now() - 1000 * 60 * 120).toISOString(),
      resolved_at: new Date(Date.now() - 1000 * 60 * 95).toISOString(),
      status: 'RESOLVED',
    },
  ];

  const allAlerts: AlertItem[] = [...state.active_alerts, ...sampleAlerts];

  const filteredAlerts = allAlerts.filter((a) => {
    if (filter === 'ACTIVE') return a.status === 'ACTIVE';
    if (filter === 'RESOLVED') return a.status === 'RESOLVED';
    return true;
  });

  const getSeverityBadge = (severity: string) => {
    switch (severity) {
      case 'CRITICAL':
        return 'bg-red-500/15 text-red-400 border-red-500/30';
      case 'WARNING':
        return 'bg-amber-500/15 text-amber-400 border-amber-500/30';
      default:
        return 'bg-sky-500/15 text-sky-400 border-sky-500/30';
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-100 tracking-tight">
            Supervisory Alert Center & Incident Audit
          </h2>
          <p className="text-sm text-slate-400">
            Deduplicated environmental alerts, automated resolution logs, and operator acknowledgments.
          </p>
        </div>

        {/* Filter Buttons */}
        <div className="flex items-center space-x-2">
          {(['ALL', 'ACTIVE', 'RESOLVED'] as const).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-3 py-1.5 rounded-xl text-xs font-mono font-semibold transition-all ${
                filter === f
                  ? 'bg-emerald-500 text-slate-950 shadow-md shadow-emerald-500/20'
                  : 'bg-slate-900 border border-slate-800 text-slate-400 hover:text-slate-200'
              }`}
            >
              {f}
            </button>
          ))}
        </div>
      </div>

      {/* Alerts Table / Feed */}
      <div className="space-y-3">
        {filteredAlerts.length === 0 ? (
          <div className="bg-slate-900/60 rounded-2xl border border-slate-800 p-12 text-center space-y-3">
            <CheckCircle2 className="w-10 h-10 text-emerald-400 mx-auto" />
            <h3 className="text-base font-bold text-slate-200 font-mono">No Alerts Matching Filter</h3>
            <p className="text-xs text-slate-500 max-w-sm mx-auto">
              All microclimate variables and actuator communications are operating nominally.
            </p>
          </div>
        ) : (
          filteredAlerts.map((alert) => (
            <div
              key={alert.alert_id}
              className={`bg-slate-900/80 rounded-2xl border p-5 flex flex-col md:flex-row md:items-center justify-between gap-4 transition-all ${
                alert.status === 'ACTIVE'
                  ? 'border-amber-500/30 shadow-lg shadow-amber-500/5'
                  : 'border-slate-800/80 opacity-80'
              }`}
            >
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-mono font-bold border ${getSeverityBadge(
                      alert.severity
                    )}`}
                  >
                    {alert.severity}
                  </span>
                  <span className="font-mono text-xs font-bold text-slate-100">{alert.type}</span>
                  <span className="text-[11px] font-mono text-slate-400">Sensor: {alert.sensor}</span>
                  <span className="text-[11px] font-mono text-slate-500">ID: {alert.alert_id}</span>
                </div>
                <p className="text-xs text-slate-300 leading-relaxed max-w-3xl">{alert.description}</p>
                <div className="text-[11px] font-mono text-slate-500 space-x-3">
                  <span>Created: {new Date(alert.created_at).toLocaleString()}</span>
                  {alert.resolved_at && (
                    <span className="text-emerald-400">
                      Resolved: {new Date(alert.resolved_at).toLocaleString()}
                    </span>
                  )}
                </div>
              </div>

              {/* Action Button */}
              <div>
                {alert.status === 'ACTIVE' ? (
                  <button
                    onClick={() => acknowledgeAlert(alert.alert_id)}
                    className="flex items-center space-x-1.5 px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-slate-950 font-mono text-xs font-bold transition-all shadow-md shadow-emerald-500/20"
                  >
                    <Check className="w-3.5 h-3.5" />
                    <span>Acknowledge</span>
                  </button>
                ) : (
                  <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-mono font-semibold bg-slate-800 text-slate-400 border border-slate-700">
                    <CheckCircle2 className="w-3.5 h-3.5 mr-1 text-emerald-400" />
                    RESOLVED
                  </span>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
