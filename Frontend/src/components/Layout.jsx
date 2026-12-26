import { Outlet, Link, useLocation, useNavigate } from 'react-router-dom';
import { Compass, Home, Bookmark, BarChart3, CalendarDays, Lightbulb, LogOut, Sparkles } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import { useAppContext } from '../context/AppContext';
import SessionToast from './SessionToast';

export default function Layout() {
  const { profile, handleLogout } = useAppContext();
  const location = useLocation();
  const navigate = useNavigate();

  const handleSignOut = async () => {
    await handleLogout();
    navigate('/login');
  };

  const navItems = [
    { path: '/explore', icon: Home, label: 'Discover' },
    { path: '/plan', icon: CalendarDays, label: 'Plan a trip', short: 'Plan' },
    { path: '/profile', icon: Bookmark, label: 'Saved places', short: 'Saved' },
    { path: '/how-it-works', icon: Lightbulb, label: 'How it works', short: 'About' },
    { path: '/evaluate', icon: BarChart3, label: 'Results' }
  ];

  const currentDate = new Date().toLocaleDateString('en-GB', { 
    weekday: 'long', 
    day: 'numeric', 
    month: 'long' 
  });
  const displayName = profile?.name ?? profile?.email?.split('@')[0] ?? 'Traveller';
  const initials = displayName
    .split(/[\s]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('') || 'T';
  const formattedName = displayName;

  return (
    <div className="min-h-screen bg-[#FDFBF7] text-[#1E3B34] font-sans flex">
      
      {/* Sidebar - Dark Green */}
      <aside className="hidden md:flex w-[280px] bg-[#1E3B34] fixed inset-y-0 left-0 z-40 flex-col px-6 py-8">
        
        {/* Logo */}
        <motion.div 
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          className="flex items-center gap-2 mb-12 cursor-pointer" 
          onClick={() => navigate('/explore')}
        >
          <div className="bg-[#E99665] text-[#1E3B34] p-1.5 rounded-lg shadow-sm">
            <Compass size={20} strokeWidth={2.5} />
          </div>
          <span className="font-medium text-xl tracking-tight text-white">wanderai</span>
        </motion.div>

        {/* Navigation */}
        <div className="flex-1">
          <div className="text-[#8b9c96] text-[10px] font-bold tracking-[0.2em] mb-4 uppercase">
            Your Travel Desk
          </div>
          <div className="space-y-1">
            {navItems.map(item => {
              const active = location.pathname === item.path || (item.path === '/explore' && location.pathname === '/');
              const Icon = item.icon;
              return (
                <Link 
                  key={item.label} 
                  to={item.path}
                  className="block relative"
                >
                  <motion.div
                    whileHover={{ x: 4 }}
                    whileTap={{ scale: 0.98 }}
                    className={`flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-semibold transition-colors ${
                      active 
                        ? 'bg-white/10 text-white' 
                        : 'text-[#8b9c96] hover:text-white hover:bg-white/5'
                    }`}
                  >
                    <Icon size={18} />
                    {item.label}
                  </motion.div>
                  {active && (
                    <motion.div 
                      layoutId="activeNavIndicator"
                      className="absolute left-0 top-2 bottom-2 w-1 bg-[#E99665] rounded-r-full"
                      transition={{ type: 'spring', stiffness: 300, damping: 30 }}
                    />
                  )}
                </Link>
              );
            })}
          </div>
        </div>

        {/* Bottom Section */}
        <div className="mt-auto space-y-6">
          <motion.div 
            whileHover={{ y: -2 }}
            className="bg-white/5 p-5 rounded-2xl border border-white/10"
          >
            <Sparkles className="text-[#E99665] mb-3 animate-pulse" size={18} />
            <h4 className="text-white font-serif text-lg leading-tight mb-2">A little more like you.</h4>
            <p className="text-[#8b9c96] text-xs leading-relaxed">
              Your choices help WanderAI get quieter, sharper and more personal.
            </p>
          </motion.div>
          
          <motion.button 
            whileHover={{ x: 4 }}
            whileTap={{ scale: 0.96 }}
            onClick={handleSignOut}
            className="flex items-center gap-3 px-2 text-[#8b9c96] hover:text-white text-sm font-semibold transition-colors w-full"
          >
            <LogOut size={18} />
            Sign out
          </motion.button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 md:ml-[280px] flex flex-col min-h-screen">
        
        {/* Phone top bar */}
        <div className="md:hidden sticky top-0 z-30 bg-[#FDFBF7]/95 backdrop-blur border-b border-gray-200/60 px-5 h-14 flex items-center justify-between">
          <Link to="/explore" className="flex items-center gap-2 py-2">
            <span className="bg-[#E99665] text-[#1E3B34] p-1.5 rounded-lg"><Compass size={18} strokeWidth={2.5} /></span>
            <span className="font-medium text-lg tracking-tight">wanderai</span>
          </Link>
          <button onClick={handleSignOut} className="flex items-center gap-2 text-sm font-semibold text-gray-600 py-2.5 pl-3">
            <LogOut size={18} /> Sign out
          </button>
        </div>

        {/* Phone navigation, within reach of the thumb */}
        <nav aria-label="Main" className="md:hidden fixed bottom-0 inset-x-0 z-40 bg-[#1E3B34] text-white/80 grid grid-cols-5 px-1 pb-[env(safe-area-inset-bottom)]">
          {navItems.map(({ path, icon: Icon, label, short }) => (
            <Link
              key={path} to={path} aria-current={location.pathname === path ? 'page' : undefined}
              className={`flex flex-col items-center justify-center gap-1 h-16 text-xs font-medium ${location.pathname === path ? 'text-[#E99665]' : ''}`}
            >
              <Icon size={22} /> {short ?? label}
            </Link>
          ))}
        </nav>

        {/* Top Header */}
        <header className="hidden md:flex h-24 px-10 items-center justify-between border-b border-gray-200/50">
          <div className="text-gray-500 text-sm font-medium">
            {currentDate}
          </div>
          <div className="flex items-center gap-4">
            <div className="text-right">
              <div className="text-sm font-bold text-[#1E3B34]">{formattedName}</div>
              <div className="text-[10px] font-bold tracking-widest uppercase text-gray-400">Curious Traveller</div>
            </div>
            <motion.div 
              whileHover={{ scale: 1.1, rotate: 5 }}
              whileTap={{ scale: 0.95 }}
              className="w-10 h-10 rounded-full bg-[#E99665] text-[#1E3B34] flex items-center justify-center font-bold text-sm shadow-sm cursor-pointer"
            >
              {initials}
            </motion.div>
          </div>
        </header>

        {/* Page Content */}
        <main className="flex-1 px-4 sm:px-5 md:px-10 pt-6 md:pt-8 pb-[calc(6rem+env(safe-area-inset-bottom))] md:pb-8">
          <AnimatePresence mode="wait">
            <motion.div
              key={location.pathname}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
              transition={{ duration: 0.35, ease: 'easeOut' }}
            >
              <Outlet />
            </motion.div>
          </AnimatePresence>
        </main>
      </div>

      <SessionToast />
    </div>
  );
}
