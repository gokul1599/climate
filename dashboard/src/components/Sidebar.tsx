import React from 'react';
import {
  Activity,
  AlertTriangle,
  Anchor,
  BarChart3,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Cloud,
  CloudRain,
  Compass,
  Database,
  FlaskConical,
  Globe,
  Globe2,
  History,
  Layers,
  LayoutDashboard,
  Map as MapIcon,
  Radio,
  Settings,
  Shield,
  ShieldCheck,
  Sprout,
  Waves,
  Wind,
  X,
} from 'lucide-react';
import { NavSection } from '../types/climate';

export interface NavItem {
  id: NavSection;
  label: string;
  icon: React.ReactNode;
}

export const NAV_ITEMS: NavItem[] = [
  { id: 'overview', label: 'Overview', icon: <LayoutDashboard className="h-4 w-4" /> },
  { id: 'earth-twin', label: 'Earth Twin 2D', icon: <Globe className="h-4 w-4" /> },
  { id: 'weather', label: 'Weather Intelligence', icon: <Cloud className="h-4 w-4" /> },
  { id: 'trust', label: 'Forecast Trust Center', icon: <ShieldCheck className="h-4 w-4" /> },
  { id: 'monsoon', label: 'Monsoon Intelligence', icon: <Compass className="h-4 w-4" /> },
  { id: 'hazards', label: 'Extreme Events', icon: <AlertTriangle className="h-4 w-4" /> },
  { id: 'hydrology', label: 'Hydrology & Water', icon: <Waves className="h-4 w-4" /> },
  { id: 'soil', label: 'Soil Moisture', icon: <Layers className="h-4 w-4" /> },
  { id: 'agriculture', label: 'Agriculture & Irrigation', icon: <Sprout className="h-4 w-4" /> },
  { id: 'ocean', label: 'Ocean & Coastal', icon: <Anchor className="h-4 w-4" /> },
  { id: 'air-quality', label: 'Air Quality', icon: <Wind className="h-4 w-4" /> },
  { id: 'nowcast', label: 'Nowcasting', icon: <Radio className="h-4 w-4" /> },
  { id: 'exposure', label: 'Impact & Exposure', icon: <Shield className="h-4 w-4" /> },
  { id: 'historical', label: 'Historical Data', icon: <History className="h-4 w-4" /> },
  { id: 'forecast', label: 'Forecast Studio', icon: <MapIcon className="h-4 w-4" /> },
  { id: 'scenarios', label: 'Scenario Lab', icon: <FlaskConical className="h-4 w-4" /> },
  { id: 'impact', label: 'Impact Explorer', icon: <Globe2 className="h-4 w-4" /> },
  { id: 'saved', label: 'Saved Simulations', icon: <Database className="h-4 w-4" /> },
  { id: 'performance', label: 'Model Performance', icon: <BarChart3 className="h-4 w-4" /> },
  { id: 'methodology', label: 'Data & Methodology', icon: <BookOpen className="h-4 w-4" /> },
  { id: 'status', label: 'System Status', icon: <Activity className="h-4 w-4" /> },
  { id: 'settings', label: 'Settings', icon: <Settings className="h-4 w-4" /> },
];

interface SidebarProps {
  active: NavSection;
  onSelect: (section: NavSection) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  modelName: string | null;
}

export const Sidebar: React.FC<SidebarProps> = ({
  active,
  onSelect,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
  modelName,
}) => {
  const navContent = (
    <div className="flex h-full flex-col justify-between border-r border-[rgba(220,228,223,0.12)] bg-[#0D1210]">
      <div>
        <div className="flex items-center justify-between border-b border-[rgba(220,228,223,0.1)] px-3 py-3.5">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#C7F36B]/40 bg-[#C7F36B]/12 text-[#C7F36B]">
              <CloudRain className="h-4 w-4" aria-hidden="true" />
            </div>
            {!collapsed && (
              <div className="truncate">
                <div className="font-display text-sm font-bold tracking-tight text-[#DCE4DF]">
                  MONSOONVERSE
                </div>
                <div className="text-[10px] text-[#AAB6AF]">Climate Digital Twin</div>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="hidden rounded-md p-1.5 text-[#AAB6AF] hover:bg-[rgba(220,228,223,0.08)] hover:text-[#DCE4DF] lg:inline-flex"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="rounded-md p-1.5 text-[#AAB6AF] hover:bg-[rgba(220,228,223,0.08)] hover:text-[#DCE4DF] lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav aria-label="Primary navigation" className="space-y-1 p-2">
          {NAV_ITEMS.map((item) => {
            const isActive = active === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelect(item.id);
                  onCloseMobile();
                }}
                aria-current={isActive ? 'page' : undefined}
                title={collapsed ? item.label : undefined}
                className={`flex min-h-[36px] w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors ${
                  isActive
                    ? 'border border-[#C7F36B]/40 bg-[#C7F36B]/12 text-[#C7F36B]'
                    : 'border border-transparent text-[#AAB6AF] hover:bg-[rgba(220,228,223,0.06)] hover:text-[#DCE4DF]'
                }`}
              >
                <span className="shrink-0">{item.icon}</span>
                {!collapsed && <span className="truncate">{item.label}</span>}
              </button>
            );
          })}
        </nav>
      </div>

      {!collapsed && (
        <div className="border-t border-[rgba(220,228,223,0.1)] p-3 text-[11px] text-[#AAB6AF]">
          <div className="truncate font-mono text-[11px] font-medium text-[#DCE4DF]">
            {modelName ?? 'Active model unavailable'}
          </div>
          <div className="mt-0.5 text-[10px] text-[#AAB6AF]/80">ERA5 2005–2021 · 32×36 (1°×1°)</div>
        </div>
      )}
    </div>
  );

  return (
    <>
      <aside className={`hidden shrink-0 lg:block ${collapsed ? 'w-14' : 'w-56'}`}>
        <div className="sticky top-0 h-screen">{navContent}</div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/75 backdrop-blur-sm"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <div className="relative z-10 w-64">{navContent}</div>
        </div>
      )}
    </>
  );
};
