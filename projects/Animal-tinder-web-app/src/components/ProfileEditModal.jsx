import React, { useState } from 'react';
import { X, Check, Camera, Plus, Trash2, Sparkles, UserCheck } from 'lucide-react';

const AVATAR_PRESETS = [
  "https://images.unsplash.com/photo-1552053831-71594a27632d?auto=format&fit=crop&w=800&q=80",
  "https://images.unsplash.com/photo-1543466835-00a7907e9de1?auto=format&fit=crop&w=800&q=80",
  "https://images.unsplash.com/photo-1514888286974-6c03e2ca1dba?auto=format&fit=crop&w=800&q=80",
  "https://images.unsplash.com/photo-1533738363-b7f9aef128ce?auto=format&fit=crop&w=800&q=80",
  "https://images.unsplash.com/photo-1585110396000-c9ffd4e4b308?auto=format&fit=crop&w=800&q=80",
  "https://images.unsplash.com/photo-1598755257130-c2aaca1f061c?auto=format&fit=crop&w=800&q=80"
];

export default function ProfileEditModal({
  isOpen,
  onClose,
  userProfile,
  onSaveProfile
}) {
  const [formData, setFormData] = useState({ ...userProfile });
  const [newPassion, setNewPassion] = useState('');

  if (!isOpen) return null;

  const handleAddPassion = (e) => {
    e?.preventDefault();
    if (!newPassion.trim()) return;
    if (!formData.passions.includes(newPassion.trim())) {
      setFormData(prev => ({
        ...prev,
        passions: [...prev.passions, newPassion.trim()]
      }));
    }
    setNewPassion('');
  };

  const handleRemovePassion = (index) => {
    setFormData(prev => ({
      ...prev,
      passions: prev.passions.filter((_, i) => i !== index)
    }));
  };

  const handleSelectPresetAvatar = (url) => {
    setFormData(prev => ({
      ...prev,
      photos: [url, ...prev.photos.slice(1)]
    }));
  };

  const handleSave = () => {
    onSaveProfile(formData);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200 select-none">
      <div 
        className="w-full max-w-lg bg-[#181c24] border border-white/10 rounded-3xl p-6 shadow-2xl overflow-hidden max-h-[85vh] flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-white/10 flex-shrink-0">
          <div className="flex items-center gap-2">
            <UserCheck className="w-5 h-5 text-[#fd267d]" />
            <h2 className="text-lg font-bold text-white">Edit Pet Profile</h2>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-full bg-white/5 text-gray-400 hover:text-white flex items-center justify-center transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Scrollable Form Body */}
        <div className="flex-1 overflow-y-auto py-4 space-y-5 pr-1">
          {/* Photos / Avatar Picker */}
          <div>
            <label className="block text-xs font-bold text-gray-400 uppercase tracking-wider mb-2">
              Profile Photo
            </label>
            <div className="flex items-center gap-4 mb-3">
              <img
                src={formData.photos[0]}
                alt="Selected Avatar"
                className="w-20 h-20 rounded-2xl object-cover border-2 border-[#fd267d]"
              />
              <div>
                <span className="text-xs text-gray-300 block mb-1">Pick a handsome preset:</span>
                <div className="flex gap-2">
                  {AVATAR_PRESETS.map((url, i) => (
                    <img
                      key={i}
                      src={url}
                      alt="Preset"
                      onClick={() => handleSelectPresetAvatar(url)}
                      className={`w-9 h-9 rounded-xl object-cover cursor-pointer border-2 transition-all hover:scale-110 ${
                        formData.photos[0] === url ? 'border-[#fd267d]' : 'border-transparent opacity-70'
                      }`}
                    />
                  ))}
                </div>
              </div>
            </div>
          </div>

          {/* Name & Age */}
          <div className="grid grid-cols-3 gap-3">
            <div className="col-span-2">
              <label className="block text-xs font-bold text-gray-400 uppercase tracking-wider mb-1">
                Pet Name
              </label>
              <input
                type="text"
                value={formData.name}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-xl text-sm text-white focus:outline-none focus:border-[#fd267d]"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-gray-400 uppercase tracking-wider mb-1">
                Age
              </label>
              <input
                type="number"
                min="0"
                max="30"
                value={formData.age}
                onChange={(e) => setFormData({ ...formData, age: Number(e.target.value) })}
                className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-xl text-sm text-white focus:outline-none focus:border-[#fd267d]"
              />
            </div>
          </div>

          {/* Species & Breed */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-gray-400 uppercase tracking-wider mb-1">
                Species
              </label>
              <select
                value={formData.species}
                onChange={(e) => setFormData({ ...formData, species: e.target.value })}
                className="w-full px-3 py-2 bg-[#212631] border border-white/10 rounded-xl text-sm text-white focus:outline-none focus:border-[#fd267d]"
              >
                <option value="Dog">Dog 🐕</option>
                <option value="Cat">Cat 🐈</option>
                <option value="Bunny">Bunny 🐇</option>
                <option value="Otter">Otter 🦦</option>
                <option value="Capybara">Capybara 🍊</option>
                <option value="Fox">Fox 🦊</option>
                <option value="Bird">Bird 🦉</option>
                <option value="Raccoon">Raccoon 🦝</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-gray-400 uppercase tracking-wider mb-1">
                Breed / Descriptor
              </label>
              <input
                type="text"
                value={formData.breed}
                onChange={(e) => setFormData({ ...formData, breed: e.target.value })}
                className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-xl text-sm text-white focus:outline-none focus:border-[#fd267d]"
              />
            </div>
          </div>

          {/* Location */}
          <div>
            <label className="block text-xs font-bold text-gray-400 uppercase tracking-wider mb-1">
              Home Turf / Location
            </label>
            <input
              type="text"
              value={formData.location}
              onChange={(e) => setFormData({ ...formData, location: e.target.value })}
              className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-xl text-sm text-white focus:outline-none focus:border-[#fd267d]"
            />
          </div>

          {/* Bio */}
          <div>
            <label className="block text-xs font-bold text-gray-400 uppercase tracking-wider mb-1">
              Pet Bio / Elevator Pitch
            </label>
            <textarea
              rows={3}
              value={formData.bio}
              onChange={(e) => setFormData({ ...formData, bio: e.target.value })}
              placeholder="What makes your tail wag? Mention favorite snacks, fears of the vacuum, etc."
              className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-xl text-sm text-white focus:outline-none focus:border-[#fd267d] resize-none"
            />
          </div>

          {/* Passions */}
          <div>
            <label className="block text-xs font-bold text-gray-400 uppercase tracking-wider mb-1">
              Passions & Quirks
            </label>
            <div className="flex flex-wrap gap-1.5 mb-2">
              {formData.passions.map((p, i) => (
                <span
                  key={i}
                  className="px-2.5 py-1 rounded-full bg-white/10 text-xs text-white flex items-center gap-1.5"
                >
                  <span>{p}</span>
                  <button
                    type="button"
                    onClick={() => handleRemovePassion(i)}
                    className="hover:text-red-400 text-gray-400"
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>

            <div className="flex gap-2">
              <input
                type="text"
                value={newPassion}
                onChange={(e) => setNewPassion(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleAddPassion(e)}
                placeholder="Add passion (e.g. Squeaky Toys)"
                className="flex-1 px-3 py-1.5 bg-white/5 border border-white/10 rounded-xl text-xs text-white focus:outline-none focus:border-[#fd267d]"
              />
              <button
                type="button"
                onClick={handleAddPassion}
                className="px-3 py-1.5 rounded-xl bg-white/10 hover:bg-white/20 text-white text-xs font-semibold"
              >
                Add
              </button>
            </div>
          </div>
        </div>

        {/* Footer buttons */}
        <div className="pt-4 border-t border-white/10 flex items-center justify-end gap-3 flex-shrink-0">
          <button
            onClick={onClose}
            className="px-4 py-2.5 rounded-full text-xs font-semibold text-gray-400 hover:text-white"
          >
            Cancel
          </button>
          <button
            onClick={handleSave}
            className="px-6 py-2.5 rounded-full bg-tinder-gradient text-white text-xs font-bold tracking-wide shadow-lg shadow-[#fd267d]/30 hover:opacity-90 transition-opacity"
          >
            SAVE PROFILE
          </button>
        </div>
      </div>
    </div>
  );
}
