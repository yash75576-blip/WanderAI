import { useState } from 'react';
import { useAppContext } from '../context/AppContext';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Compass, ArrowLeft, ArrowRight, Loader2, AlertCircle } from 'lucide-react';
import GoogleButton from '../components/GoogleButton';
import { motion, AnimatePresence } from 'framer-motion';

/** The sign-in page, or the sign-up page with `signUp`. */
export default function Login({ signUp = false }) {
  const { profile, handleLogin, handleRegister, handleGoogle } = useAppContext();
  const navigate = useNavigate();
  const location = useLocation();

  const isLogin = !signUp;
  const [isLoading, setIsLoading] = useState(false);
  const [formError, setFormError] = useState('');
  const [email, setEmail] = useState(location.state?.email ?? '');
  const [password, setPassword] = useState('');
  const [name, setName] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  // A Google sign-in waiting for the password of the email account it belongs to.
  const [waiting, setWaiting] = useState(null);

  const withGoogle = async (credential, existingPassword) => {
    setFormError('');
    setIsLoading(true);
    const result = await handleGoogle(credential, existingPassword);
    setIsLoading(false);
    if (result.success) {
      navigate('/explore');
    } else if (result.needsPassword) {
      setPassword('');
      setWaiting(credential);
    } else {
      setFormError(result.error);
    }
  };

  const onSubmit = async (e) => {
    e.preventDefault();
    setFormError('');

    // Client-side validation
    if (!isLogin) {
      if (!name.trim()) {
        setFormError('Please enter your name.');
        return;
      }
      if (password.length < 8) {
        setFormError('Password must be at least 8 characters.');
        return;
      }
      if (password !== confirmPassword) {
        setFormError('Passwords do not match.');
        return;
      }
    }

    setIsLoading(true);
    let result;

    if (isLogin) {
      result = await handleLogin(email, password);
    } else {
      result = await handleRegister(name, email, password);
    }

    setIsLoading(false);

    if (result.success) {
      navigate('/explore');
    } else {
      setFormError(result.error ?? 'Something went wrong. Please try again.');
    }
  };

  if (profile) return <Navigate to="/explore" replace />;

  return (
    <div className="min-h-screen flex text-[#1E3B34] font-sans selection:bg-[#E99665] selection:text-white overflow-hidden">

      {/* Left Column - Deep Green */}
      <div className="hidden lg:flex w-1/2 bg-[#1E3B34] relative flex-col p-12 overflow-hidden">
        <motion.div
          animate={{ scale: [1, 1.06, 1] }}
          transition={{ duration: 10, repeat: Infinity, ease: 'easeInOut' }}
          className="absolute top-1/2 left-1/2 -translate-y-1/2 border-[0.5px] border-[#E99665]/20 rounded-full w-[400px] h-[400px]"
        />
        <motion.div
          animate={{ scale: [1, 1.09, 1] }}
          transition={{ duration: 14, repeat: Infinity, ease: 'easeInOut' }}
          className="absolute top-1/2 left-1/2 -translate-y-1/2 -translate-x-12 border-[0.5px] border-[#E99665]/20 rounded-full w-[500px] h-[500px]"
        />

        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className="flex items-center gap-2 relative z-10"
        >
          <div className="bg-[#E99665] text-[#1E3B34] p-1.5 rounded-lg shadow-md">
            <Compass size={20} strokeWidth={2.5} />
          </div>
          <span className="font-medium text-xl tracking-tight text-white">wanderai</span>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
          className="relative z-10 max-w-sm my-auto"
        >
          <div className="text-[#E99665] text-[10px] font-bold tracking-[0.2em] mb-4 uppercase">
            {isLogin ? 'Welcome back' : 'Your next chapter'}
          </div>
          <h1 className="text-5xl font-serif text-white tracking-tight leading-tight mb-4">
            The best trips<br />
            <span className="text-[#E99665] italic">feel like yours.</span>
          </h1>
          <p className="text-white/60 text-sm leading-relaxed">
            A calmer way to discover the places that fit the way you move through the world.
          </p>
        </motion.div>
      </div>

      {/* Right Column - Cream */}
      <div className="w-full lg:w-1/2 bg-[#FDFBF7] flex flex-col px-6 py-6 sm:p-8 md:p-16 relative">

        <Link to="/" className="inline-flex items-center gap-2 text-sm text-gray-500 hover:text-[#1E3B34] transition-colors w-fit py-2 mb-8 md:mb-16 lg:mb-24">
          <ArrowLeft size={16} /> Back to WanderAI
        </Link>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="max-w-[440px] w-full mx-auto flex-1 flex flex-col justify-center"
        >
          <div className="mb-8 md:mb-10">
            <div className="text-[#E99665] text-[10px] font-bold tracking-[0.2em] mb-4 uppercase">
              {isLogin ? 'Sign in' : 'Sign up'}
            </div>
            <h2 className="text-3xl sm:text-4xl md:text-[2.75rem] font-serif text-[#1E3B34] tracking-tight leading-tight mb-4">
              {isLogin ? 'Good to see you again.' : "Let's find your kind of place."}
            </h2>
            <p className="text-gray-500 text-sm leading-relaxed">
              {isLogin
                ? 'Pick up a thread, revisit a saved place, or start with whatever is on your mind.'
                : 'Create a small home base for the trips that feel like you.'}
            </p>
          </div>

          {/* Error banner */}
          <AnimatePresence>
            {formError && (
              <motion.div
                initial={{ opacity: 0, y: -8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                className="mb-5 flex items-start gap-2 bg-red-50 border border-red-200 text-red-700 rounded-xl px-4 py-3 text-sm"
              >
                <AlertCircle size={16} className="mt-0.5 shrink-0" />
                <span>{formError}</span>
              </motion.div>
            )}
          </AnimatePresence>

          {waiting && (
            <form onSubmit={(e) => { e.preventDefault(); withGoogle(waiting, password); }} className="space-y-5">
              <p className="text-sm leading-relaxed">
                You already have a WanderAI account with this email. Enter its password once to connect Google. After that, either way of signing in works.
              </p>
              <label className="block space-y-2">
                <span className="text-[10px] font-bold tracking-[0.2em] uppercase text-gray-500">WanderAI password</span>
                <input
                  type="password" required autoFocus autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)}
                  className="w-full bg-white border border-gray-200 rounded-xl px-4 py-3.5 text-sm focus:outline-none focus:ring-2 focus:ring-[#1E3B34]/20 transition-all"
                />
              </label>
              <button disabled={isLoading} className="w-full bg-[#1E3B34] hover:bg-[#152a25] text-white rounded-xl py-3.5 text-sm font-semibold disabled:opacity-70">
                Connect Google and sign in
              </button>
              <button type="button" onClick={() => { setWaiting(null); setPassword(''); setFormError(''); }} className="w-full text-xs font-bold hover:underline">
                Go back
              </button>
            </form>
          )}

          <div hidden={Boolean(waiting)}>
          <form onSubmit={onSubmit} className="space-y-5">
            <AnimatePresence mode="popLayout">
              {!isLogin && (
                <motion.div
                  key="name-field"
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: 'auto' }}
                  exit={{ opacity: 0, height: 0 }}
                  className="space-y-2 overflow-hidden"
                >
                  <label className="text-[10px] font-bold tracking-[0.2em] uppercase text-gray-500">Your Name</label>
                  <input
                    type="text"
                    placeholder="Mira Shah"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required={!isLogin}
                    className="w-full bg-white border border-gray-200 rounded-xl px-4 py-3.5 text-sm focus:outline-none focus:ring-2 focus:ring-[#1E3B34]/20 transition-all"
                  />
                </motion.div>
              )}
            </AnimatePresence>

            <div className="space-y-2">
              <label className="text-[10px] font-bold tracking-[0.2em] uppercase text-gray-500">Email Address</label>
              <input
                type="email"
                required
                placeholder="mira@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full bg-white border border-gray-200 rounded-xl px-4 py-3.5 text-sm focus:outline-none focus:ring-2 focus:ring-[#1E3B34]/20 transition-all"
              />
            </div>

            <div className="space-y-2">
              <label className="text-[10px] font-bold tracking-[0.2em] uppercase text-gray-500">Password</label>
              <input
                type="password"
                required
                placeholder={isLogin ? 'Your password' : '8 characters minimum'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full bg-white border border-gray-200 rounded-xl px-4 py-3.5 text-sm focus:outline-none focus:ring-2 focus:ring-[#1E3B34]/20 transition-all"
              />
            </div>

            <AnimatePresence mode="popLayout">
              {!isLogin && (
                <motion.div
                  key="confirm-field"
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: 'auto' }}
                  exit={{ opacity: 0, height: 0 }}
                  className="space-y-2 overflow-hidden"
                >
                  <label className="text-[10px] font-bold tracking-[0.2em] uppercase text-gray-500">Confirm Password</label>
                  <input
                    type="password"
                    required={!isLogin}
                    placeholder="One more time"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    className="w-full bg-white border border-gray-200 rounded-xl px-4 py-3.5 text-sm focus:outline-none focus:ring-2 focus:ring-[#1E3B34]/20 transition-all"
                  />
                </motion.div>
              )}
            </AnimatePresence>

            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              type="submit"
              disabled={isLoading}
              className="w-full bg-[#1E3B34] hover:bg-[#152a25] text-white rounded-xl py-3.5 text-sm font-semibold flex items-center justify-center gap-2 transition-all mt-4 disabled:opacity-70 shadow-lg"
            >
              {isLoading ? (
                <Loader2 className="animate-spin" size={16} />
              ) : (
                <>
                  {isLogin ? 'Sign in' : 'Create my account'} <ArrowRight size={16} />
                </>
              )}
            </motion.button>
          </form>

          <GoogleButton onCredential={withGoogle} />

          <div className="text-center mt-8 text-xs text-gray-500">
            {isLogin ? 'New to WanderAI? ' : 'Already have an account? '}
            <Link to={isLogin ? '/signup' : '/login'} state={{ email }} className="inline-block py-2 font-bold text-[#1E3B34] hover:underline">
              {isLogin ? 'Create an account' : 'Sign in'}
            </Link>
          </div>
          </div>
          <p className="text-center mt-6 text-xs text-gray-500">
            By continuing you agree to the <Link to="/terms" className="underline">terms</Link> and <Link to="/privacy" className="underline">privacy policy</Link>.
          </p>
        </motion.div>
      </div>
    </div>
  );
}
