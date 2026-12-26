import { Compass, ArrowRight, Sparkles, MapPin, Waves } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { useState } from 'react';
import { useAppContext } from '../context/AppContext';
import { PhotoLabel } from '../components/PlaceArt';

export default function Landing() {
  const navigate = useNavigate();
  const { handleDemo, profile } = useAppContext();
  const begin = () => navigate(profile ? '/explore' : '/signup');
  const [demo, setDemo] = useState({ starting: false, error: '' });

  const openDemo = async () => {
    setDemo({ starting: true, error: '' });
    const result = await handleDemo();
    if (result.success) navigate('/explore');
    else setDemo({ starting: false, error: result.error });
  };

  const containerVariants = {
    hidden: { opacity: 0 },
    visible: {
      opacity: 1,
      transition: {
        staggerChildren: 0.15,
        delayChildren: 0.1,
      },
    },
  };

  const itemVariants = {
    hidden: { opacity: 0, y: 24 },
    visible: {
      opacity: 1,
      y: 0,
      transition: { duration: 0.6, ease: [0.22, 1, 0.36, 1] },
    },
  };

  return (
    <div className="min-h-screen bg-[#FDFBF7] text-[#1E3B34] font-sans selection:bg-[#E99665] selection:text-white overflow-hidden">
      {/* Navbar */}
      <nav className="max-w-[1400px] mx-auto px-4 min-[360px]:px-5 sm:px-6 py-5 md:py-8 flex items-center justify-between gap-2">
        <motion.div 
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.5 }}
          className="flex items-center gap-2"
        >
          <div className="bg-[#1E3B34] text-white p-2 rounded-xl shadow-md">
            <Compass size={20} strokeWidth={2.5} />
          </div>
          <span className="font-medium text-xl tracking-tight">wanderai</span>
        </motion.div>
        
        <motion.div 
          initial={{ opacity: 0, x: 20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.5 }}
          className="flex items-center gap-2 sm:gap-6"
        >
          <Link to="/login" className="font-semibold text-sm whitespace-nowrap px-2 min-[360px]:px-3 py-2.5 sm:px-0 hover:opacity-70 transition-opacity">
            Sign in
          </Link>
          <motion.button 
            whileHover={{ scale: 1.04 }}
            whileTap={{ scale: 0.96 }}
            onClick={begin}
            className="bg-[#1E3B34] hover:bg-[#152a25] text-white px-4 min-[360px]:px-5 sm:px-6 py-2.5 rounded-full text-sm font-semibold whitespace-nowrap flex items-center gap-2 shadow-lg hover:shadow-xl transition-shadow"
          >
            <span className="sm:hidden">Sign up</span>
            <span className="hidden sm:inline">Begin wandering</span> <ArrowRight size={16} className="hidden sm:block" />
          </motion.button>
        </motion.div>
      </nav>

      {/* Main Hero */}
      <main className="max-w-[1400px] mx-auto px-5 sm:px-6 pt-6 sm:pt-8 pb-12 sm:pb-20 grid lg:grid-cols-2 gap-12 lg:gap-8 items-center lg:min-h-[calc(100vh-104px)]">
        
        {/* Left Content */}
        <motion.div 
          variants={containerVariants}
          initial="hidden"
          animate="visible"
          className="flex flex-col justify-center max-w-xl"
        >
          <motion.div variants={itemVariants} className="text-[#E99665] text-xs font-bold tracking-[0.2em] mb-6">
            TRAVEL, WITH A POINT OF VIEW
          </motion.div>
          
          <motion.h1 variants={itemVariants} className="text-6xl sm:text-[4.5rem] lg:text-[6.5rem] leading-[0.95] font-serif tracking-tight mb-6 sm:mb-8 text-[#1E3B34]">
            Go where<br/>
            <span className="italic">you are.</span>
          </motion.h1>
          
          <motion.p variants={itemVariants} className="text-gray-500 text-lg md:text-xl leading-relaxed mb-8 sm:mb-10 max-w-md">
            WanderAI pays attention to the way you travel — then finds the quiet lane, the perfect table, the view you didn't know to ask for.
          </motion.p>
          
          <motion.div variants={itemVariants} className="flex flex-col sm:flex-row sm:items-center gap-3 sm:gap-6">
            <motion.button 
              whileHover={{ scale: 1.05, boxShadow: '0 20px 25px -5px rgba(30, 59, 52, 0.25)' }}
              whileTap={{ scale: 0.97 }}
              onClick={begin}
              className="bg-[#1E3B34] hover:bg-[#152a25] text-white px-8 py-4 rounded-full font-semibold flex items-center justify-center gap-3 transition-all"
            >
              Find your kind of place <ArrowRight size={20} />
            </motion.button>
            <button
              onClick={openDemo}
              disabled={demo.starting}
              className="py-3 font-semibold text-[#1E3B34] underline underline-offset-4 hover:opacity-70 disabled:opacity-50"
            >
              {demo.starting ? 'Starting…' : 'Try the demo, no sign-up'}
            </button>
          </motion.div>
          {demo.error && <p role="alert" className="mt-4 text-sm text-red-700">{demo.error}</p>}
        </motion.div>

        {/* Right Image Grid/Feature */}
        <motion.div 
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.8, delay: 0.2, ease: [0.22, 1, 0.36, 1] }}
          className="relative h-full w-full min-h-[440px] sm:min-h-[480px] flex items-center"
        >
          <div className="absolute inset-0 right-0 lg:-right-12 rounded-[28px] sm:rounded-[40px] overflow-hidden shadow-2xl">
            <motion.img 
              whileHover={{ scale: 1.03 }}
              transition={{ duration: 0.7 }}
              src="/cities/alleppey.webp"
              alt="A houseboat on the backwaters near Alleppey, Kerala" 
              className="w-full h-full object-cover"
            />
            
            <PhotoLabel city="Alleppey" credit className="absolute top-5 inset-x-5 sm:inset-x-auto sm:top-auto sm:bottom-4 sm:right-6 text-right" />

            {/* Top Right Tag */}
            <div className="hidden sm:block absolute top-6 right-6 bg-[#E99665] text-[#1E3B34] px-4 py-1.5 rounded-full text-xs font-bold tracking-widest backdrop-blur-md bg-opacity-90 shadow-md">
              01 / CURIOUS
            </div>
          </div>

          {/* Floating Quote Card */}
          <motion.div 
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, delay: 0.5 }}
            className="animate-float absolute bottom-4 inset-x-4 sm:inset-x-auto sm:-bottom-6 sm:-left-6 lg:-left-12 bg-[#F6F4F0]/95 backdrop-blur-md p-6 sm:p-8 rounded-[22px] sm:rounded-[28px] shadow-2xl sm:max-w-[320px] border border-white/60"
          >
            <div className="flex items-center gap-2 text-gray-500 text-xs font-bold tracking-widest mb-4">
              <div className="bg-[#FDFBF7] p-1.5 rounded-full text-[#E99665] shadow-sm">
                <Sparkles size={14} />
              </div>
              A THOUGHT FROM WANDERAI
            </div>
            <h3 className="font-serif text-2xl text-[#1E3B34] leading-tight mb-6">
              "Try arriving with nowhere to be."
            </h3>
            <div className="text-gray-400 text-sm font-medium">
              Kerala, in a different light
            </div>
          </motion.div>
        </motion.div>

      </main>

      {/* Details Section */}
      <section className="max-w-[1400px] mx-auto px-5 sm:px-6 py-14 md:py-24">
        <motion.div 
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-50px' }}
          transition={{ duration: 0.6 }}
          className="grid md:grid-cols-2 gap-6 md:gap-12 items-end mb-10 md:mb-16"
        >
          <div>
            <div className="text-[#E99665] text-[10px] font-bold tracking-[0.2em] mb-4 uppercase">
              Not another top ten list
            </div>
            <h2 className="text-3xl md:text-4xl font-serif text-[#1E3B34] tracking-tight leading-tight">
              The details are the<br />destination.
            </h2>
          </div>
          <p className="text-gray-500 text-sm leading-relaxed max-w-md">
            A rooftop is not just a rooftop. It is the one with jasmine on the
            stairs, a patient cook behind the counter, and a view that turns
            golden at 5:12. We look for the details that make somewhere yours.
          </p>
        </motion.div>

        {/* Cards Grid */}
        <div className="grid md:grid-cols-[1.5fr_1fr] gap-6">
          {/* Green Card */}
          <motion.div 
            initial={{ opacity: 0, y: 30 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            whileHover={{ y: -4, scale: 1.01 }}
            transition={{ duration: 0.4 }}
            className="bg-[#1E3B34] rounded-[24px] p-7 md:p-8 flex flex-col justify-between min-h-[200px] md:min-h-[250px] relative overflow-hidden group shadow-lg cursor-pointer" 
            onClick={begin}
          >
            <div className="flex justify-between items-start gap-6">
              <Waves className="text-[#E99665] shrink-0" size={24} />
              <div className="text-[#8b9c96] text-[10px] font-bold tracking-[0.2em] uppercase text-right">
                Good instincts, better context
              </div>
            </div>
            <h3 className="text-2xl md:text-3xl font-serif text-white tracking-tight mt-6">
              Less scrolling.<br />
              <span className="text-[#E99665]">More arriving.</span>
            </h3>
          </motion.div>

          {/* Orange Card */}
          <motion.div 
            initial={{ opacity: 0, y: 30 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            whileHover={{ y: -4, scale: 1.01 }}
            transition={{ duration: 0.4, delay: 0.1 }}
            className="bg-[#E29C68] rounded-[24px] p-7 md:p-8 flex flex-col justify-between min-h-[200px] md:min-h-[250px] shadow-lg cursor-pointer" 
            onClick={begin}
          >
            <MapPin className="text-[#1E3B34]" size={24} />
            <h3 className="text-2xl md:text-3xl font-serif text-[#1E3B34] tracking-tight leading-tight mt-6">
              Start with a feeling.<br />
              We'll help with the map.
            </h3>
          </motion.div>
        </div>
      </section>

      {/* Footer Section */}
      <footer className="bg-[#EAE5DA] mt-6 md:mt-12 pt-20 md:pt-32 pb-8 px-5 sm:px-6 text-center">
        <motion.div 
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.6 }}
          className="max-w-2xl mx-auto mb-20 md:mb-32"
        >
          <div className="text-[#E99665] text-[10px] font-bold tracking-[0.2em] mb-6 uppercase">
            When you're ready
          </div>
          <h2 className="text-4xl md:text-[4.5rem] font-serif text-[#1E3B34] tracking-tight leading-[1.05] md:leading-[0.9] mb-10 md:mb-12">
            There's a world<br />
            <span className="italic">with your<br />name on it.</span>
          </h2>
          <motion.button 
            whileHover={{ scale: 1.06 }}
            whileTap={{ scale: 0.96 }}
            onClick={begin}
            className="bg-[#1E3B34] hover:bg-[#152a25] text-white px-8 py-3.5 rounded-full font-semibold inline-flex items-center gap-3 shadow-xl transition-all"
          >
            Meet WanderAI <ArrowRight size={18} />
          </motion.button>
        </motion.div>

        {/* Footer Bottom */}
        <div className="max-w-[1400px] mx-auto border-t border-[#1E3B34]/10 pt-8 flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <div className="bg-[#1E3B34] text-white p-1.5 rounded-lg">
              <Compass size={16} strokeWidth={2.5} />
            </div>
            <span className="font-medium text-lg tracking-tight text-[#1E3B34]">wanderai</span>
          </div>
          <div className="text-[#1E3B34]/70 text-xs font-medium flex flex-col md:flex-row items-center md:gap-4">
            <span>© 2026 WanderAI · Travel at your own pace.</span>
            <span className="flex gap-4">
              <Link to="/privacy" className="py-3 underline underline-offset-4">Privacy policy</Link>
              <Link to="/terms" className="py-3 underline underline-offset-4">Terms</Link>
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}
