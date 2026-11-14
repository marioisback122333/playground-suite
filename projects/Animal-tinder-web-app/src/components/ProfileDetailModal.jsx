import React, { useState } from 'react';
import { 
  X, 
  MapPin, 
  CheckCircle2, 
  Music, 
  Heart, 
  Star, 
  Share2, 
  ShieldCheck, 
  Flame,
  Volume2,
  ChevronLeft,
  ChevronRight,
  Sparkles,
  Info
} from 'lucide-react';
import { playSound } from '../utils/sound';

export default function ProfileDetailModal({
  pet,
  onClose,
  onSwipe,
  soundEnabled
}) {
  const [photoIndex, setPhotoIndex] = useState(0);
  const [playingAnthem, setPlayingAnthem] = useState(false);

  if (!pet) return null;

  const handleAction = (direction) => {
    if (soundEnabled) {
      if (direction === 'right') playSound('like');
      if (direction === 'left') playSound('nope');
      if (direction === 'up') playSound('superlike');
    }
    onClose();
    onSwipe(direction);
  };

  const toggleAnthem = () => {
    setPlayingAnthem(!playingAnthem);
    if (!playingAnthem && soundEnabled) {
      playSound('message');
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-0 sm:p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
      <div 
        className="relative w-full max-w-lg h-full sm:h-[90vh] bg-[#161a22] sm:rounded-3xl overflow-hidden flex flex-col border border-white/10 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Close Button top floating */}
        <button
          onClick={onClose}
          className="absolute top-4 right-4 z-40 w-9 h-9 rounded-full bg-black/60 text-white flex items-center justify-center hover:bg-black/80 backdrop-blur-md transition-transform hover:scale-105"
        >
          <X className="w-5 h-5" />
        </button>

        {/* Scrollable Content */}
        <div className="flex-1 overflow-y-auto pb-24">
          {/* Photo Gallery Header */}
          <div className="relative h-96 w-full bg-black">
            <img 
              src={pet.photos[photoIndex]} 
              alt={pet.name}
              className="w-full h-full object-cover select-none"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-[#161a22] via-transparent to-black/30" />

            {/* Segment indicators */}
            <div className="absolute top-3 left-4 right-14 flex gap-1.5 z-20">
              {pet.photos.map((_, idx) => (
                <div
                  key={idx}
                  onClick={() => setPhotoIndex(idx)}
                  className="h-1 flex-1 rounded-full overflow-hidden bg-white/30 cursor-pointer backdrop-blur-sm"
                >
                  <div 
                    className={`h-full bg-white transition-all duration-300 ${
                      idx === photoIndex ? 'w-full' : 'w-0'
                    }`}
                  />
                </div>
              ))}
            </div>

            {/* Arrow navigators */}
            {pet.photos.length > 1 && (
              <>
                <button
                  onClick={() => setPhotoIndex((p) => (p - 1 + pet.photos.length) % pet.photos.length)}
                  className="absolute left-3 top-1/2 -translate-y-1/2 w-8 h-8 rounded-full bg-black/40 text-white flex items-center justify-center hover:bg-black/60 backdrop-blur-sm"
                >
                  <ChevronLeft className="w-5 h-5" />
                </button>
                <button
                  onClick={() => setPhotoIndex((p) => (p + 1) % pet.photos.length)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 w-8 h-8 rounded-full bg-black/40 text-white flex items-center justify-center hover:bg-black/60 backdrop-blur-sm"
                >
                  <ChevronRight className="w-5 h-5" />
                </button>
              </>
            )}

            {/* Down arrow to close */}
            <button 
              onClick={onClose}
              className="absolute -bottom-4 right-6 w-10 h-10 rounded-full bg-tinder-gradient text-white flex items-center justify-center shadow-lg hover:scale-110 transition-transform z-30"
              title="Close Details"
            >
              <ChevronRight className="w-6 h-6 rotate-90" />
            </button>
          </div>

          {/* Profile Details Body */}
          <div className="p-6 space-y-6">
            {/* Header info */}
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-3xl font-extrabold text-white">
                  {pet.name}
                </h1>
                <span className="text-3xl font-light text-gray-300">
                  {pet.age}
                </span>
                {pet.verified && (
                  <CheckCircle2 className="w-6 h-6 text-blue-400 fill-blue-400/20" />
                )}
              </div>

              <div className="flex items-center gap-2 text-sm text-gray-400 mt-1">
                <MapPin className="w-4 h-4 text-[#fd267d]" />
                <span>{pet.distance} miles away • {pet.location}</span>
              </div>

              <div className="mt-2 inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/10 text-xs font-semibold text-gray-200">
                <span>{pet.species}</span>
                <span>•</span>
                <span>{pet.breed}</span>
              </div>
            </div>

            <hr className="border-white/10" />

            {/* About Me / Bio */}
            <div>
              <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-2">
                About Me
              </h3>
              <p className="text-sm text-gray-200 leading-relaxed">
                {pet.bio}
              </p>
            </div>

            {/* Passions */}
            <div>
              <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-2">
                Passions & Quirks
              </h3>
              <div className="flex flex-wrap gap-2">
                {pet.passions.map((passion, i) => (
                  <span 
                    key={i}
                    className="px-3 py-1.5 rounded-full bg-white/5 border border-white/15 text-xs text-gray-200 font-medium flex items-center gap-1.5"
                  >
                    <span>🐾</span>
                    <span>{passion}</span>
                  </span>
                ))}
              </div>
            </div>

            {/* Lifestyle */}
            {pet.lifestyle && (
              <div>
                <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-3">
                  Pet Lifestyle
                </h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <div className="p-3 rounded-2xl bg-white/5 border border-white/5">
                    <span className="text-[11px] text-gray-400 block">Diet</span>
                    <span className="text-xs font-semibold text-white">🥗 {pet.lifestyle.diet}</span>
                  </div>
                  <div className="p-3 rounded-2xl bg-white/5 border border-white/5">
                    <span className="text-[11px] text-gray-400 block">Activity Level</span>
                    <span className="text-xs font-semibold text-white">⚡ {pet.lifestyle.activityLevel}</span>
                  </div>
                  <div className="p-3 rounded-2xl bg-white/5 border border-white/5">
                    <span className="text-[11px] text-gray-400 block">Living Space</span>
                    <span className="text-xs font-semibold text-white">🏡 {pet.lifestyle.livingSituation}</span>
                  </div>
                  <div className="p-3 rounded-2xl bg-white/5 border border-white/5">
                    <span className="text-[11px] text-gray-400 block">Social Vibe</span>
                    <span className="text-xs font-semibold text-white">🐶 {pet.lifestyle.socialStyle}</span>
                  </div>
                </div>
              </div>
            )}

            {/* Spotify Anthem */}
            {pet.spotifyAnthem && (
              <div>
                <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                  <Music className="w-3.5 h-3.5 text-emerald-400" />
                  <span>My Animal Anthem</span>
                </h3>
                <div 
                  onClick={toggleAnthem}
                  className="p-3.5 rounded-2xl bg-gradient-to-r from-emerald-950/40 to-[#182a20] border border-emerald-500/30 flex items-center justify-between cursor-pointer hover:border-emerald-400 transition-colors"
                >
                  <div className="flex items-center gap-3">
                    <div className={`w-11 h-11 rounded-xl bg-emerald-500/20 flex items-center justify-center text-emerald-400 ${playingAnthem ? 'animate-spin' : ''}`}>
                      <Music className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="text-sm font-bold text-white">{pet.spotifyAnthem.title}</div>
                      <div className="text-xs text-emerald-300">{pet.spotifyAnthem.artist}</div>
                    </div>
                  </div>
                  <div className="text-xs text-emerald-400 font-semibold px-2 py-1 rounded-full bg-emerald-500/10">
                    {playingAnthem ? 'Playing 🎵' : 'Preview ▶'}
                  </div>
                </div>
              </div>
            )}

            {/* Prompts / Conversation Starters */}
            {pet.promptAnswers && pet.promptAnswers.length > 0 && (
              <div className="space-y-3">
                <h3 className="text-xs font-bold text-gray-400 uppercase tracking-wider">
                  Pet Prompts
                </h3>
                {pet.promptAnswers.map((item, idx) => (
                  <div key={idx} className="p-4 rounded-2xl bg-white/5 border border-white/5 space-y-1">
                    <span className="text-xs font-medium text-[#fd267d]">
                      {item.question}
                    </span>
                    <p className="text-sm font-bold text-white">
                      "{item.answer}"
                    </p>
                  </div>
                ))}
              </div>
            )}

            {/* Report & Share */}
            <div className="pt-4 flex items-center justify-between text-xs text-gray-500">
              <span>Share {pet.name}'s Profile</span>
              <button 
                onClick={() => {
                  navigator.clipboard?.writeText(window.location.href);
                  alert(`Copied ${pet.name}'s profile link! 🐾`);
                }}
                className="flex items-center gap-1 hover:text-white transition-colors"
              >
                <Share2 className="w-4 h-4" />
                <span>Share</span>
              </button>
            </div>
          </div>
        </div>

        {/* Floating Action Buttons at Bottom */}
        <div className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-[#161a22] via-[#161a22]/95 to-transparent border-t border-white/10 flex items-center justify-center gap-6">
          <button
            onClick={() => handleAction('left')}
            className="w-14 h-14 rounded-full bg-[#1f242e] hover:bg-red-500/20 text-red-500 border border-red-500/30 flex items-center justify-center transition-all hover:scale-110 active:scale-95 shadow-lg"
            title="Nope"
          >
            <X className="w-7 h-7 stroke-[2.5]" />
          </button>

          <button
            onClick={() => handleAction('up')}
            className="w-12 h-12 rounded-full bg-[#1f242e] hover:bg-sky-500/20 text-sky-400 border border-sky-400/30 flex items-center justify-center transition-all hover:scale-110 active:scale-95 shadow-lg"
            title="Super Like"
          >
            <Star className="w-6 h-6 fill-current" />
          </button>

          <button
            onClick={() => handleAction('right')}
            className="w-14 h-14 rounded-full bg-[#1f242e] hover:bg-green-500/20 text-green-400 border border-green-400/30 flex items-center justify-center transition-all hover:scale-110 active:scale-95 shadow-lg"
            title="Like"
          >
            <Heart className="w-7 h-7 fill-current" />
          </button>
        </div>
      </div>
    </div>
  );
}
