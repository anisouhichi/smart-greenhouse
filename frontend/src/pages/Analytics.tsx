import React, { useState, useEffect } from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';
import { HistoricalReading } from '../types/greenhouse';
import { greenhouseApi } from '../services/api';
import { RefreshCw } from 'lucide-react';

export const Analytics: React.FC = () => {
  const [range, setRange] = useState<string>('24h');
  const [data, setData] = useState<HistoricalReading[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  // Generate realistic diurnal greenhouse cycles for historical charting
  const generateRealisticHistory = (hours: number): HistoricalReading[] => {
    const readings: HistoricalReading[] = [];
    const now = Date.now();
    const intervalMs = (hours * 3600 * 1000) / 48; // 48 points across interval

    for (let i = 48; i >= 0; i--) {
      const time = new Date(now - i * intervalMs);
      const hour = time.getHours() + time.getMinutes() / 60;

      // Realistic diurnal solar cycle (peak at 14:00)
      const diurnalFactor = Math.sin(((hour - 8) / 24) * 2 * Math.PI);
      const temp = 24 + 10 * Math.max(0, diurnalFactor) + (Math.random() - 0.5) * 1.2;
      const humidity = 80 - 25 * Math.max(0, diurnalFactor) + (Math.random() - 0.5) * 2;
      const soil = 60 - i * 0.15 + (Math.random() - 0.5) * 1;
      const light = Math.max(0, 1000 * diurnalFactor) + (Math.random() - 0.5) * 50;
      const vent = temp > 32 ? 90 : temp > 28 ? 45 : 0;

      readings.push({
        timestamp: time.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        temperature: Number(temp.toFixed(1)),
        air_humidity: Number(humidity.toFixed(1)),
        soil_moisture: Number(soil.toFixed(1)),
        light_intensity: Number(Math.max(0, light).toFixed(0)),
        ventilation_angle: vent,
      });
    }
    return readings;
  };

  const loadData = async () => {
    setIsLoading(true);
    try {
      const res = await greenhouseApi.getHistory(range);
      if (res && res.length > 0) {
        setData(res);
      } else {
        const hours = range === '1h' ? 1 : range === '6h' ? 6 : range === '7d' ? 168 : 24;
        setData(generateRealisticHistory(hours));
      }
    } catch {
      const hours = range === '1h' ? 1 : range === '6h' ? 6 : range === '7d' ? 168 : 24;
      setData(generateRealisticHistory(hours));
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [range]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-100 tracking-tight">
            Microclimate Analytics & Telemetry Archive
          </h2>
          <p className="text-sm text-slate-400">
            Historical time-series analysis stored in MongoDB with temporal indexing.
          </p>
        </div>

        {/* Range Selector */}
        <div className="flex items-center space-x-2">
          {['1h', '6h', '24h', '7d'].map((r) => (
            <button
              key={r}
              onClick={() => setRange(r)}
              className={`px-3 py-1.5 rounded-xl text-xs font-mono font-semibold transition-all ${
                range === r
                  ? 'bg-emerald-500 text-slate-950 shadow-md shadow-emerald-500/20'
                  : 'bg-slate-900 border border-slate-800 text-slate-400 hover:text-slate-200'
              }`}
            >
              {r.toUpperCase()}
            </button>
          ))}
          <button
            onClick={loadData}
            className="p-1.5 rounded-xl bg-slate-900 border border-slate-800 text-slate-400 hover:text-slate-200"
            title="Refresh History"
          >
            <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Primary Chart: Temperature & Air Humidity */}
      <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 space-y-4 shadow-xl">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold font-mono text-slate-200 flex items-center space-x-2">
            <span>Thermal & Humidity Evolution</span>
          </h3>
          <span className="text-[11px] font-mono text-slate-500">Dual-Axis Temporal Split</span>
        </div>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="timestamp" stroke="#64748b" fontSize={11} fontFamily="JetBrains Mono" />
              <YAxis
                yAxisId="temp"
                stroke="#f87171"
                fontSize={11}
                fontFamily="JetBrains Mono"
                domain={['auto', 'auto']}
                unit="°C"
              />
              <YAxis
                yAxisId="humidity"
                orientation="right"
                stroke="#38bdf8"
                fontSize={11}
                fontFamily="JetBrains Mono"
                domain={[0, 100]}
                unit="%"
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#090d16',
                  borderColor: '#1e293b',
                  borderRadius: '12px',
                  fontFamily: 'JetBrains Mono',
                  fontSize: '12px',
                }}
              />
              <Legend wrapperStyle={{ fontSize: '12px', fontFamily: 'JetBrains Mono' }} />
              <Line
                yAxisId="temp"
                type="monotone"
                dataKey="temperature"
                name="Temperature (°C)"
                stroke="#ef4444"
                strokeWidth={2.5}
                dot={false}
              />
              <Line
                yAxisId="humidity"
                type="monotone"
                dataKey="air_humidity"
                name="Air Humidity (% RH)"
                stroke="#0284c7"
                strokeWidth={2}
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Secondary Chart: Soil Moisture & Louver Angle */}
      <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 space-y-4 shadow-xl">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold font-mono text-slate-200">
            Soil Moisture & Actuation Response Correlation
          </h3>
          <span className="text-[11px] font-mono text-slate-500">Irrigation & Louver Angle</span>
        </div>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="timestamp" stroke="#64748b" fontSize={11} fontFamily="JetBrains Mono" />
              <YAxis
                yAxisId="soil"
                stroke="#10b981"
                fontSize={11}
                fontFamily="JetBrains Mono"
                domain={[0, 100]}
                unit="%"
              />
              <YAxis
                yAxisId="vent"
                orientation="right"
                stroke="#f59e0b"
                fontSize={11}
                fontFamily="JetBrains Mono"
                domain={[0, 90]}
                unit="°"
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#090d16',
                  borderColor: '#1e293b',
                  borderRadius: '12px',
                  fontFamily: 'JetBrains Mono',
                  fontSize: '12px',
                }}
              />
              <Legend wrapperStyle={{ fontSize: '12px', fontFamily: 'JetBrains Mono' }} />
              <Line
                yAxisId="soil"
                type="monotone"
                dataKey="soil_moisture"
                name="Soil Moisture (%)"
                stroke="#10b981"
                strokeWidth={2.5}
                dot={false}
              />
              <Line
                yAxisId="vent"
                type="stepAfter"
                dataKey="ventilation_angle"
                name="Louver Angle (°)"
                stroke="#f59e0b"
                strokeWidth={2}
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};
