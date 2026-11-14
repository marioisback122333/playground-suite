import React, { useState } from 'react';
import { 
  Flame, 
  Sparkles, 
  Volume2, 
  VolumeX, 
  SlidersHorizontal, 
  Zap, 
  Globe, 
  RotateCcw,
  User
} from 'lucide-react';
import { playSound } from '../utils/sound';

export default function Navbar({
  soundEnabled,
  setSoundEnabled,
  boostActive,
  onActivateBoost,
  boostTimer,
  onOpenSettings,
  onOpenProfile,
  onOpenPassport,
  currentLocation,
  onResetDeck
}) {
  const [showGoldModal, setShowGoldModal] = useState(false);

  const toggleSound = () => {
    const next = !soundEnabled;
    setSoundEnabled(next);
    if (next) playSound('like');
  };

  return (
    <header className="h-16 bg-[#181c24] border-b border-white/10 px-4 flex items-center justify-between z-30 select-none">
      {/* Brand logo */}
      <div className="flex items-center gap-3">
        <div className="relative flex items-center justify-center">
          <div className="w-10 h-10 rounded-2xl bg-tinder-gradient flex items-center justify-center shadow-lg shadow-[#fd267d]/30 transform rotate-[-6deg] hover:rotate-0 transition-transform">
            <span className="text-2xl">🐾</span>
          </div>
          <Flame className="w-4 h-4 text-white absolute -top-1 -right-1 fill-white filter drop-shadow" />
        </div>
        <div>
          <div className="flex items-center gap-1.5">
            <span className="font-black text-2xl tracking-tight text-tinder-gradient">pawsr</span>
            <span className="text-[10px] uppercase font-bold tracking-widest px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-400 border border-amber-500/30">
              Gold
            </span>
          </div>
          <p className="text-[10px] text-gray-400 -mt-1 hidden sm:block">Match. Bark. Date.</p>
        </div>
      </div>

      {/* Location / Passport indicator */}
      <button 
        onClick={onOpenPassport}
        className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-full bg-white/5 hover:bg-white/10 border border-white/10 text-xs text-gray-300 transition-colors"
        title="Change location with Animal Passport"
      >
        <Globe className="w-3.5 h-3.5 text-blue-400 animate-spin-slow" />
        <span>{currentLocation}</span>
      </button>

      {/* Action buttons */}
      <div className="flex items-center gap-2 sm:gap-3">
        {/* Reset Deck */}
        <button
          onClick={onResetDeck}
          className="p-2 rounded-full text-gray-400 hover:text-white hover:bg-white/10 transition-colors"
          title="Reset Cards Deck"
        >
          <RotateCcw className="w-5 h-5" />
        </button>

        {/* Boost Button */}
        <button
          onClick={onActivateBoost}
          disabled={boostActive}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold transition-all shadow-md ${
            boostActive
              ? 'bg-purple-600 text-white shadow-purple-500/40 animate-pulse'
              : 'bg-purple-950/60 hover:bg-purple-900/80 text-purple-300 border border-purple-500/40 hover:scale-105'
          }`}
          title="Boost your profile for 30 minutes"
        >
          <Zap className={`w-4 h-4 fill-current ${boostActive ? 'text-amber-300' : 'text-purple-400'}`} />
          <span>{boostActive ? `${boostTimer}s BOOST` : 'BOOST'}</span>
        </button>

        {/* Sound toggle */}
        <button
          onClick={toggleSound}
          className="p-2 rounded-full text-gray-400 hover:text-white hover:bg-white/10 transition-colors"
          title={soundEnabled ? 'Mute sounds' : 'Enable sounds'}
        >
          {soundEnabled ? (
            <Volume2 className="w-5 h-5 text-green-400" />
          ) : (
            <VolumeX className="w-5 h-5 text-gray-500" />
          )}
        </button>

        {/* Discovery Filter */}
        <button
          onClick={onOpenSettings}
          className="p-2 rounded-full text-gray-400 hover:text-white hover:bg-white/10 transition-colors"
          title="Discovery Filters"
        >
          <SlidersHorizontal className="w-5 h-5" />
        </button>

        {/* User Profile avatar */}
        <button
          onClick={onOpenProfile}
          className="p-1 rounded-full border-2 border-[#fd267d] hover:scale-105 transition-transform"
          title="My Pet Profile"
        >
          <img
            src="https://images.unsplash.com/photo-1552053831-71594a27632d?auto=format&fit=crop&w=120&q=80"
            alt="My Profile"
            className="w-8 h-8 rounded-full object-cover"
          />
        </button>
      </div>
    </header>
  );
}
