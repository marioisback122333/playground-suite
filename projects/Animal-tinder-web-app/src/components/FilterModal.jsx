import React from 'react';
import { X, Check, SlidersHorizontal, Sparkles } from 'lucide-react';
import { EXPLORE_CATEGORIES } from '../data/animals';

export default function FilterModal({
  isOpen,
  onClose,
  filters,
  setFilters,
  onResetFilters
}) {
  if (!isOpen) return null;

  const speciesOptions = [
    { label: "All Animals 🐾", value: "All" },
    { label: "Dogs Only 🐕", value: "Dog" },
    { label: "Cats Only 🐈", value: "Cat" },
    { label: "Bunnies Only 🐇", value: "Bunny" },
    { label: "Wild & Exotics 🦝", value: "Exotic" }
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200 select-none">
      <div 
        className="w-full max-w-md bg-[#181c24] border border-white/10 rounded-3xl p-6 shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between pb-4 border-b border-white/10">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="w-5 h-5 text-[#fd267d]" />
            <h2 className="text-lg font-bold text-white">Discovery Settings</h2>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-full bg-white/5 text-gray-400 hover:text-white flex items-center justify-center transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="py-5 space-y-6 max-h-[70vh] overflow-y-auto pr-1">
          {/* Species Selection */}
          <div>
            <label className="block text-xs font-bold text-gray-400 uppercase tracking-wider mb-2.5">
              Looking for Species
            </label>
            <div className="grid grid-cols-2 gap-2">
              {speciesOptions.map((opt) => (
                <button
                  key={opt.value}
                  onClick={() => setFilters(prev => ({ ...prev, species: opt.value }))}
                  className={`p-2.5 rounded-xl text-xs font-medium text-left border transition-all ${
                    filters.species === opt.value
                      ? 'bg-[#fd267d]/20 border-[#fd267d] text-white'
                      : 'bg-white/5 border-white/5 text-gray-300 hover:bg-white/10'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          {/* Maximum Distance Slider */}
          <div>
            <div className="flex justify-between items-center mb-2">
              <label className="text-xs font-bold text-gray-400 uppercase tracking-wider">
                Maximum Distance
              </label>
              <span className="text-xs font-bold text-[#fd267d]">
                {filters.maxDistance} miles
              </span>
            </div>
            <input
              type="range"
              min="1"
              max="50"
              value={filters.maxDistance}
              onChange={(e) => setFilters(prev => ({ ...prev, maxDistance: Number(e.target.value) }))}
              className="w-full accent-[#fd267d] cursor-pointer"
            />
            <div className="flex justify-between text-[10px] text-gray-500 mt-1">
              <span>1 mile (Dog Park)</span>
              <span>50 miles (Whole County)</span>
            </div>
          </div>

          {/* Age Range Slider */}
          <div>
            <div className="flex justify-between items-center mb-2">
              <label className="text-xs font-bold text-gray-400 uppercase tracking-wider">
                Maximum Age
              </label>
              <span className="text-xs font-bold text-[#fd267d]">
                Up to {filters.maxAge} years old
              </span>
            </div>
            <input
              type="range"
              min="1"
              max="15"
              value={filters.maxAge}
              onChange={(e) => setFilters(prev => ({ ...prev, maxAge: Number(e.target.value) }))}
              className="w-full accent-[#fd267d] cursor-pointer"
            />
            <div className="flex justify-between text-[10px] text-gray-500 mt-1">
              <span>1 yr (Puppy / Kitten)</span>
              <span>15 yrs (Wise Elder)</span>
            </div>
          </div>

          {/* Verified Only Toggle */}
          <div className="flex items-center justify-between p-3.5 rounded-2xl bg-white/5 border border-white/5">
            <div>
              <span className="text-sm font-semibold text-white block">Verified Good Pets Only</span>
              <span className="text-xs text-gray-400">Only show pets with the official blue paw checkmark</span>
            </div>
            <button
              onClick={() => setFilters(prev => ({ ...prev, verifiedOnly: !prev.verifiedOnly }))}
              className={`w-12 h-6 rounded-full transition-colors relative ${
                filters.verifiedOnly ? 'bg-blue-500' : 'bg-white/20'
              }`}
            >
              <span 
                className={`absolute top-1 w-4 h-4 rounded-full bg-white transition-transform ${
                  filters.verifiedOnly ? 'right-1' : 'left-1'
                }`} 
              />
            </button>
          </div>
        </div>

        {/* Footer buttons */}
        <div className="pt-4 border-t border-white/10 flex items-center justify-between gap-3">
          <button
            onClick={onResetFilters}
            className="px-4 py-2.5 rounded-full text-xs font-semibold text-gray-400 hover:text-white hover:bg-white/5 transition-colors"
          >
            Reset
          </button>
          <button
            onClick={onClose}
            className="flex-1 py-2.5 rounded-full bg-tinder-gradient text-white text-xs font-bold tracking-wide shadow-lg shadow-[#fd267d]/30 hover:opacity-90 transition-opacity"
          >
            APPLY FILTERS
          </button>
        </div>
      </div>
    </div>
  );
}
