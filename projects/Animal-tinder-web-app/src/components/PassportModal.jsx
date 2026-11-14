import React from 'react';
import { X, Globe, MapPin, Check, Sparkles } from 'lucide-react';
import { playSound } from '../utils/sound';

const PASSPORT_DESTINATIONS = [
  { id: 'nyc', name: 'Central Bark, NY', country: 'United States', flag: '🇺🇸', description: 'Famous park full of golden retrievers & squirrel chasers.' },
  { id: 'tokyo', name: 'Shibuya Cat Street', country: 'Tokyo, Japan', flag: '🇯🇵', description: 'High-tech feline cafes and adorable Shiba Inus.' },
  { id: 'london', name: 'Hyde Bark', country: 'London, UK', flag: '🇬🇧', description: 'Royal corgis, aristocratic swans, and gentle drizzle.' },
  { id: 'paris', name: 'Parc des Buttes', country: 'Paris, France', flag: '🇫🇷', description: 'Chic poodles sharing croissant crumbs in style.' },
  { id: 'serengeti', name: 'Serengeti Waterhole', country: 'Tanzania', flag: '🇹🇿', description: 'Wild capybaras, chill otters, and kingly lions.' },
  { id: 'sydney', name: 'Bondi Dog Beach', country: 'Sydney, Australia', flag: '🇦🇺', description: 'Surfer dogs, beach zoomies, and warm ocean breeze.' }
];

export default function PassportModal({
  isOpen,
  onClose,
  currentLocation,
  onSelectLocation,
  soundEnabled
}) {
  if (!isOpen) return null;

  const handleSelect = (dest) => {
    if (soundEnabled) playSound('like');
    onSelectLocation(dest.name);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200 select-none">
      <div 
        className="w-full max-w-md bg-[#181c24] border border-white/10 rounded-3xl p-6 shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between pb-4 border-b border-white/10">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded-full bg-blue-500/20 text-blue-400 flex items-center justify-center">
              <Globe className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-white">Animal Passport</h2>
              <span className="text-[11px] text-blue-400 font-semibold">Tinder Gold Feature</span>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-full bg-white/5 text-gray-400 hover:text-white flex items-center justify-center transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <p className="text-xs text-gray-400 py-3">
          Teleport your pet anywhere on Earth! Swipe and match with furry friends before your vacation or explore distant species.
        </p>

        <div className="space-y-2 py-2 max-h-[55vh] overflow-y-auto pr-1">
          {PASSPORT_DESTINATIONS.map((dest) => {
            const isSelected = currentLocation === dest.name;
            return (
              <div
                key={dest.id}
                onClick={() => handleSelect(dest)}
                className={`p-3.5 rounded-2xl border cursor-pointer transition-all flex items-start justify-between ${
                  isSelected
                    ? 'bg-blue-600/20 border-blue-500'
                    : 'bg-white/5 border-white/5 hover:bg-white/10 hover:border-white/15'
                }`}
              >
                <div className="flex items-start gap-3">
                  <span className="text-2xl mt-0.5">{dest.flag}</span>
                  <div>
                    <div className="flex items-center gap-1.5">
                      <span className="font-bold text-sm text-white">{dest.name}</span>
                    </div>
                    <span className="text-[11px] text-gray-400 block">{dest.country}</span>
                    <p className="text-[11px] text-gray-300 mt-1">{dest.description}</p>
                  </div>
                </div>

                {isSelected && (
                  <div className="w-6 h-6 rounded-full bg-blue-500 text-white flex items-center justify-center flex-shrink-0">
                    <Check className="w-3.5 h-3.5 stroke-[3]" />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
