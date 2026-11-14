import React, { useState, useEffect } from 'react';
import confetti from 'canvas-confetti';
import { Heart, Send, Sparkles, MessageCircle, X } from 'lucide-react';
import { playSound } from '../utils/sound';

export default function MatchModal({
  matchPet,
  userProfile,
  onClose,
  onSendMessage,
  soundEnabled
}) {
  const [message, setMessage] = useState('');

  useEffect(() => {
    if (soundEnabled) {
      playSound('match');
    }

    // Launch celebratory confetti burst
    try {
      confetti({
        particleCount: 80,
        spread: 70,
        origin: { y: 0.6 },
        colors: ['#fd267d', '#ff7854', '#22c55e', '#38bdf8', '#facc15']
      });

      const timeout = setTimeout(() => {
        confetti({
          particleCount: 50,
          angle: 60,
          spread: 55,
          origin: { x: 0 }
        });
        confetti({
          particleCount: 50,
          angle: 120,
          spread: 55,
          origin: { x: 1 }
        });
      }, 300);

      return () => clearTimeout(timeout);
    } catch (e) {
      // Confetti fallback
    }
  }, [matchPet]);

  if (!matchPet) return null;

  const handleSend = (e) => {
    e?.preventDefault();
    const textToSend = message.trim() || `Hey ${matchPet.name}! Nice to meet you! 🐾`;
    onSendMessage(matchPet.id, textToSend);
  };

  const quickPicks = [
    "Woof! Fancy a walk? 🐾",
    "Did you say treats?! 🦴",
    "You have gorgeous fur ✨",
    "Laser dot chase later? 🔴"
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/90 backdrop-blur-md animate-in fade-in duration-300">
      <div 
        className="relative w-full max-w-md bg-[#161a22] border border-white/15 rounded-3xl p-6 sm:p-8 text-center shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Close Button */}
        <button
          onClick={onClose}
          className="absolute top-4 right-4 w-8 h-8 rounded-full bg-white/10 text-gray-400 hover:text-white flex items-center justify-center transition-colors"
        >
          <X className="w-4 h-4" />
        </button>

        {/* Ambient glow */}
        <div className="absolute -top-24 left-1/2 -translate-x-1/2 w-64 h-64 bg-[#fd267d]/20 blur-3xl rounded-full pointer-events-none" />

        {/* Header Title */}
        <div className="relative mb-6">
          <span className="text-4xl sm:text-5xl font-black italic tracking-tight text-tinder-gradient uppercase block drop-shadow-lg animate-bounce-subtle">
            It's a Match!
          </span>
          <p className="text-xs text-gray-300 mt-1">
            You and <span className="text-white font-bold">{matchPet.name}</span> liked each other's vibes!
          </p>
        </div>

        {/* Overlapping circular avatars */}
        <div className="relative flex items-center justify-center h-32 mb-6">
          {/* User Pet */}
          <div className="relative z-10 -mr-4 transform hover:scale-105 transition-transform">
            <div className="w-24 h-24 rounded-full p-1 bg-tinder-gradient shadow-xl animate-pulse-ring">
              <img
                src={userProfile.photos[0]}
                alt={userProfile.name}
                className="w-full h-full rounded-full object-cover border-2 border-[#161a22]"
              />
            </div>
            <span className="absolute bottom-0 right-1 text-lg">🐾</span>
          </div>

          {/* Heart icon center badge */}
          <div className="relative z-20 w-10 h-10 rounded-full bg-white text-[#fd267d] flex items-center justify-center shadow-lg border-2 border-[#161a22]">
            <Heart className="w-5 h-5 fill-current" />
          </div>

          {/* Match Pet */}
          <div className="relative z-10 -ml-4 transform hover:scale-105 transition-transform">
            <div className="w-24 h-24 rounded-full p-1 bg-tinder-gradient shadow-xl animate-pulse-ring">
              <img
                src={matchPet.photos[0]}
                alt={matchPet.name}
                className="w-full h-full rounded-full object-cover border-2 border-[#161a22]"
              />
            </div>
            <span className="absolute bottom-0 left-1 text-lg">❤️</span>
          </div>
        </div>

        {/* Quick icebreakers */}
        <div className="flex flex-wrap justify-center gap-1.5 mb-4">
          {quickPicks.map((pick, i) => (
            <button
              key={i}
              type="button"
              onClick={() => setMessage(pick)}
              className="text-[11px] px-2.5 py-1 rounded-full bg-white/5 hover:bg-white/15 border border-white/10 text-gray-300 transition-colors"
            >
              {pick}
            </button>
          ))}
        </div>

        {/* Send message input */}
        <form onSubmit={handleSend} className="relative mb-3">
          <input
            type="text"
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder={`Say something to ${matchPet.name}...`}
            className="w-full py-3 pl-4 pr-12 rounded-full bg-white/10 border border-white/15 text-white placeholder-gray-400 text-sm focus:outline-none focus:border-[#fd267d] transition-colors"
          />
          <button
            type="submit"
            className="absolute right-1.5 top-1.5 bottom-1.5 px-4 rounded-full bg-tinder-gradient text-white flex items-center justify-center hover:opacity-90 transition-opacity"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>

        {/* Keep Swiping button */}
        <button
          onClick={onClose}
          className="w-full py-2.5 rounded-full border border-white/15 text-gray-300 hover:text-white hover:bg-white/5 text-xs font-semibold tracking-wide transition-colors"
        >
          KEEP SWIPING
        </button>
      </div>
    </div>
  );
}
