import React, { useState } from 'react';
import { X, Crown, Check, Sparkles, Heart, Zap, RotateCcw, Globe, Flame } from 'lucide-react';
import { playSound } from '../utils/sound';

export default function GoldModal({
  isOpen,
  onClose,
  allPets,
  matches,
  onInstantMatch,
  soundEnabled
}) {
  const [unlocked, setUnlocked] = useState(false);

  if (!isOpen) return null;

  // Potential admirers that haven't been matched yet
  const admirers = allPets.filter(p => !matches.some(m => m.id === p.id)).slice(0, 4);

  const handleUnlockVIP = () => {
    setUnlocked(true);
    if (soundEnabled) playSound('superlike');
  };

  const handleMatchWithAdmirer = (pet) => {
    if (soundEnabled) playSound('like');
    onInstantMatch(pet);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/85 backdrop-blur-md animate-in fade-in duration-200 select-none">
      <div 
        className="w-full max-w-md bg-[#161a22] border border-amber-500/40 rounded-3xl p-6 sm:p-7 shadow-2xl overflow-hidden text-center relative"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Glow behind */}
        <div className="absolute -top-20 left-1/2 -translate-x-1/2 w-64 h-64 bg-amber-500/20 blur-3xl rounded-full pointer-events-none" />

        {/* Close Button */}
        <button
          onClick={onClose}
          className="absolute top-4 right-4 w-8 h-8 rounded-full bg-white/10 text-gray-400 hover:text-white flex items-center justify-center transition-colors z-20"
        >
          <X className="w-4 h-4" />
        </button>

        {/* Crown & Brand */}
        <div className="relative mb-3 flex flex-col items-center">
          <div className="w-14 h-14 rounded-2xl bg-tinder-gold flex items-center justify-center shadow-lg shadow-amber-500/30 mb-2 transform rotate-[-4deg]">
            <Crown className="w-8 h-8 text-black fill-current" />
          </div>
          <h2 className="text-2xl font-black tracking-tight text-white flex items-center gap-1.5">
            <span>Pawsr</span>
            <span className="bg-tinder-gold text-black text-xs font-extrabold px-2 py-0.5 rounded-md">
              GOLD
            </span>
          </h2>
          <p className="text-xs text-amber-300/90 font-medium mt-1">
            See who barks at you before you swipe!
          </p>
        </div>

        {/* Who Liked You Grid Teaser */}
        <div className="my-4">
          <div className="flex items-center justify-between mb-2 px-1">
            <span className="text-xs font-bold text-gray-300">Secret Admirers ({admirers.length})</span>
            <span className="text-[11px] text-amber-400 font-semibold">
              {unlocked ? "Unlocked ✨" : "Blurred Preview"}
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
            {admirers.map((pet) => (
              <div 
                key={pet.id} 
                className="relative rounded-2xl overflow-hidden h-28 border border-white/10 group shadow-md"
              >
                <img
                  src={pet.photos[0]}
                  alt={pet.name}
                  className={`w-full h-full object-cover transition-all duration-300 ${
                    unlocked ? 'filter-none scale-105' : 'filter blur-md brightness-75'
                  }`}
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent" />
                
                {unlocked ? (
                  <div className="absolute inset-0 p-2 flex flex-col justify-between">
                    <span className="text-[10px] font-bold text-white text-left truncate">
                      {pet.name}, {pet.age}
                    </span>
                    <button
                      onClick={() => handleMatchWithAdmirer(pet)}
                      className="w-full py-1 bg-tinder-gradient rounded-full text-[10px] font-bold text-white shadow hover:scale-105 transition-transform"
                    >
                      Match! 🐾
                    </button>
                  </div>
                ) : (
                  <div className="absolute inset-0 flex flex-col items-center justify-center p-2 text-center">
                    <Heart className="w-5 h-5 text-amber-400 fill-amber-400 animate-pulse mb-1" />
                    <span className="text-[10px] font-bold text-white">Likes You</span>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Perks list */}
        <div className="text-left space-y-2 py-3 border-y border-white/10 my-4 text-xs">
          <div className="flex items-center gap-2 text-gray-200">
            <Check className="w-4 h-4 text-amber-400 flex-shrink-0" />
            <span><strong>See Who Liked You</strong> & Match Instantly</span>
          </div>
          <div className="flex items-center gap-2 text-gray-200">
            <RotateCcw className="w-4 h-4 text-amber-400 flex-shrink-0" />
            <span><strong>Unlimited Rewinds</strong> – Never regret a left swipe</span>
          </div>
          <div className="flex items-center gap-2 text-gray-200">
            <Globe className="w-4 h-4 text-amber-400 flex-shrink-0" />
            <span><strong>Animal Passport</strong> – Match worldwide</span>
          </div>
          <div className="flex items-center gap-2 text-gray-200">
            <Zap className="w-4 h-4 text-amber-400 flex-shrink-0" />
            <span><strong>Free Super Likes & Boosts</strong> every session</span>
          </div>
        </div>

        {/* Unlock Button */}
        {!unlocked ? (
          <button
            onClick={handleUnlockVIP}
            className="w-full py-3.5 rounded-full bg-tinder-gold text-black font-extrabold text-sm tracking-wide shadow-lg shadow-amber-500/30 hover:brightness-110 active:scale-95 transition-all flex items-center justify-center gap-2"
          >
            <Sparkles className="w-4 h-4 text-black fill-current" />
            <span>CLAIM FREE VIP ACCESS</span>
          </button>
        ) : (
          <div className="p-2.5 rounded-2xl bg-amber-500/20 border border-amber-500/40 text-amber-300 text-xs font-semibold">
            🎉 VIP Gold perks activated! Click "Match!" on any secret admirer above.
          </div>
        )}
      </div>
    </div>
  );
}
