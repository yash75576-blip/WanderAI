import { useAppContext } from '../context/AppContext';
import { Sparkles, X } from 'lucide-react';
import { useState, useEffect } from 'react';

export default function SessionToast() {
  const { toastMessage } = useAppContext();
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (toastMessage) {
      setVisible(true);
      const timer = setTimeout(() => setVisible(false), 3800);
      return () => clearTimeout(timer);
    }
  }, [toastMessage]);

  if (!visible) return null;

  return (
    <div className="fixed bottom-[calc(5rem+env(safe-area-inset-bottom))] inset-x-4 md:inset-x-auto md:bottom-6 md:right-6 z-50 animate-slide-up flex items-center gap-3 bg-brand-900 text-brand-50 px-5 py-3 rounded-2xl shadow-xl border border-brand-700 md:max-w-sm">
      <div className="bg-brand-700/50 p-2 rounded-full">
        <Sparkles size={18} className="text-brand-300 animate-pulse" />
      </div>
      <div className="flex-1 text-sm font-medium leading-tight">
        {toastMessage}
      </div>
      <button onClick={() => setVisible(false)} aria-label="Close" className="p-2 text-brand-400 hover:text-white transition-colors">
        <X size={16} />
      </button>
    </div>
  );
}
