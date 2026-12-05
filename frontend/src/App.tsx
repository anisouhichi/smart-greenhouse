import React from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { TwinProvider } from './context/TwinContext';
import { Navbar } from './components/layout/Navbar';
import { Sidebar } from './components/layout/Sidebar';
import { Overview } from './pages/Overview';
import { DigitalTwinView } from './pages/DigitalTwinView';
import { Analytics } from './pages/Analytics';
import { AIPredictions } from './pages/AIPredictions';
import { EquipmentControl } from './pages/EquipmentControl';
import { SimulationLab } from './pages/SimulationLab';
import { AlertCenter } from './pages/AlertCenter';

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <TwinProvider>
        <div className="min-h-screen bg-slate-950 flex flex-col font-sans selection:bg-emerald-500 selection:text-slate-950">
          <Navbar />
          <div className="flex-1 flex flex-col md:flex-row overflow-hidden">
            <Sidebar />
            <main className="flex-1 overflow-y-auto p-4 sm:p-6 md:p-8 bg-slate-950/40">
              <div className="max-w-7xl mx-auto">
                <Routes>
                  <Route path="/" element={<Overview />} />
                  <Route path="/twin" element={<DigitalTwinView />} />
                  <Route path="/analytics" element={<Analytics />} />
                  <Route path="/predictions" element={<AIPredictions />} />
                  <Route path="/control" element={<EquipmentControl />} />
                  <Route path="/simulation" element={<SimulationLab />} />
                  <Route path="/alerts" element={<AlertCenter />} />
                </Routes>
              </div>
            </main>
          </div>
        </div>
      </TwinProvider>
    </BrowserRouter>
  );
};

export default App;
