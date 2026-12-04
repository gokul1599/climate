import React, { useState } from 'react';
import { AppSettings, DbStatus, NavSection } from '../types/climate';
import { Sidebar } from './Sidebar';
import { Topbar } from './Topbar';

interface AppShellProps {
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  backendHealthy: boolean | null;
  modelName: string | null;
  dbStatus: DbStatus | null;
  inferenceMs: number | null;
  settings: AppSettings;
  children: React.ReactNode;
}

export const AppShell: React.FC<AppShellProps> = ({
  activeSection,
  onSelectSection,
  backendHealthy,
  modelName,
  dbStatus,
  inferenceMs,
  settings,
  children,
}) => {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div
      className={`min-h-screen bg-[#080B0A] text-[#DCE4DF] flex ${
        settings.reducedMotion ? 'reduced-motion' : ''
      }`}
    >
      <a
        href="#main-content"
        className="visually-hidden fixed left-3 top-3 z-50 rounded-lg bg-[#C7F36B] px-3 py-2 text-xs font-semibold text-[#080B0A]"
      >
        Skip to main content
      </a>
      <Sidebar
        active={activeSection}
        onSelect={onSelectSection}
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((c) => !c)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
        modelName={modelName}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar
          activeSection={activeSection}
          backendHealthy={backendHealthy}
          modelName={modelName}
          dbStatus={dbStatus}
          inferenceMs={inferenceMs}
          onOpenMobileMenu={() => setMobileOpen(true)}
        />
        <main
          id="main-content"
          tabIndex={-1}
          key={activeSection}
          className="mv-page-enter mx-auto w-full max-w-7xl flex-1 space-y-6 px-4 py-6 sm:px-6"
        >
          {children}
        </main>
      </div>
    </div>
  );
};
