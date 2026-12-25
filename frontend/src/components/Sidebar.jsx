import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  LayoutDashboard,
  Upload,
  FolderOpen,
  MessageSquareText,
  GitCompare,
  FileBarChart2,
  Shield,
  LogOut,
  Menu,
  X,
  FlaskConical,
  Languages,
} from 'lucide-react';
import { BrandLogo } from './Navbar';
import { useAuth } from '../context/AuthContext';
import { APP_LANGUAGES } from '../i18n';

const NAV_LINKS = [
  { to: '/dashboard', key: 'nav.dashboard', icon: LayoutDashboard },
  { to: '/upload', key: 'nav.upload', icon: Upload },
  { to: '/documents', key: 'nav.documents', icon: FolderOpen },
  { to: '/assistant', key: 'nav.assistant', icon: MessageSquareText },
  { to: '/compare', key: 'nav.compare', icon: GitCompare },
  { to: '/reports', key: 'nav.reports', icon: FileBarChart2 },
  { to: '/privacy', key: 'nav.privacy', icon: Shield },
];

export default function Sidebar({ children }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { t, i18n } = useTranslation();
  const { user, logout, isMockMode, changeLanguage } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const renderSidebarContent = (onItemClick) => (
    <div className="flex h-full flex-col bg-navy-900 text-slate-200">
      {/* Brand */}
      <div className="flex h-16 items-center justify-between border-b border-navy-800 px-5">
        <BrandLogo dark />
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-navy-800 hover:text-white lg:hidden"
          aria-label="Close sidebar"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-5" aria-label="Dashboard">
        {NAV_LINKS.map(({ to, key, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            onClick={onItemClick}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3.5 py-2.5 text-sm font-medium transition-colors duration-150 ${
                isActive
                  ? 'bg-blue-600/20 text-white ring-1 ring-inset ring-blue-400/30'
                  : 'text-slate-300 hover:bg-navy-800 hover:text-white'
              }`
            }
          >
            <Icon className="h-[18px] w-[18px] shrink-0" />
            <span>{t(key)}</span>
          </NavLink>
        ))}
      </nav>

      {/* Application-Wide Language Selector */}
      <div className="mx-3 mb-3 rounded-lg border border-navy-800 bg-navy-800/60 px-3 py-2.5">
        <label
          htmlFor="sidebar-language-select"
          className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-300"
        >
          <Languages className="h-3.5 w-3.5 text-blue-300" />
          <span>{t('nav.language')}</span>
        </label>
        <select
          id="sidebar-language-select"
          value={i18n.language || 'en'}
          onChange={(e) => changeLanguage(e.target.value)}
          aria-label={t('nav.language')}
          className="w-full rounded-md border border-navy-700 bg-navy-900 px-2.5 py-1.5 text-xs font-medium text-white focus:border-blue-400 focus:outline-none"
        >
          {APP_LANGUAGES.map((lang) => (
            <option key={lang.code} value={lang.code}>
              {lang.name} ({lang.nativeName})
            </option>
          ))}
        </select>
      </div>

      {/* Environment indicator (honest dev disclosure) */}
      {isMockMode && (
        <div className="mx-3 mb-3 rounded-lg border border-blue-400/20 bg-blue-500/10 px-3 py-2.5 text-xs text-blue-100">
          <div className="flex items-center gap-1.5 font-semibold text-blue-200">
            <FlaskConical className="h-3.5 w-3.5 shrink-0" />
            <span>Preview Mode Active</span>
          </div>
          <p className="mt-1 leading-relaxed text-blue-100/80">
            Using temporary sample data. Set <code className="text-white">VITE_USE_MOCK_API=false</code> to connect to the live API.
          </p>
        </div>
      )}

      {/* User & Logout */}
      <div className="border-t border-navy-800 p-3">
        <div className="mb-2 flex items-center gap-3 rounded-lg bg-navy-800/70 px-3 py-2.5">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-blue-600/30 text-xs font-bold text-blue-200">
            {(user?.name || 'U')
              .split(' ')
              .map((part) => part[0])
              .join('')
              .slice(0, 2)
              .toUpperCase()}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-white">
              {user?.name || 'Account User'}
            </p>
            <p className="truncate text-xs text-slate-400">
              {user?.email || 'Authenticated Session'}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center gap-3 rounded-lg px-3.5 py-2.5 text-sm font-medium text-slate-300 transition-colors hover:bg-red-500/15 hover:text-red-200"
        >
          <LogOut className="h-[18px] w-[18px] shrink-0" />
          <span>{t('nav.logout')}</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#f7f8fa]">
      {/* Desktop Fixed Sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:flex lg:w-64 lg:flex-col">
        {renderSidebarContent()}
      </aside>

      {/* Mobile Drawer Overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-navy-950/50 backdrop-blur-[2px]"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex w-72 max-w-[82vw] flex-col shadow-2xl">
            {renderSidebarContent(() => setMobileOpen(false))}
          </aside>
        </div>
      )}

      {/* Main Content Shell */}
      <div className="flex min-w-0 flex-1 flex-col lg:pl-64">
        {/* Mobile Top Bar */}
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-slate-200 bg-white px-4 lg:hidden">
          <BrandLogo />
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 hover:text-navy-900"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {children}
        </main>
      </div>
    </div>
  );
}
