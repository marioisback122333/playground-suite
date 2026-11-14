import React, { useState } from 'react';
import { 
  Heart, 
  MessageCircle, 
  Flame, 
  Sparkles, 
  CheckCircle2, 
  ShieldCheck, 
  Crown,
  Search,
  ChevronRight
} from 'lucide-react';

export default function Sidebar({
  userProfile,
  matches,
  conversations,
  activeChatPetId,
  onSelectChat,
  onOpenProfile,
  onOpenGoldModal,
  likedCount
}) {
  const [activeTab, setActiveTab] = useState('matches'); // 'matches' | 'messages'
  const [searchQuery, setSearchQuery] = useState('');

  // Filtered matches/conversations
  const filteredMatches = matches.filter(m => 
    m.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
    m.species.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <aside className="w-full md:w-80 lg:w-96 h-full flex flex-col bg-[#161a22] border-r border-white/10 select-none">
      {/* User Header bar */}
      <div className="p-4 flex items-center justify-between border-b border-white/10 bg-[#1a1f29]">
        <button 
          onClick={onOpenProfile}
          className="flex items-center gap-3 text-left group hover:opacity-90 transition-opacity"
        >
          <div className="relative">
            <img 
              src={userProfile.photos[0]} 
              alt={userProfile.name}
              className="w-11 h-11 rounded-full object-cover border-2 border-[#fd267d]"
            />
            <span className="absolute bottom-0 right-0 w-3.5 h-3.5 bg-green-500 border-2 border-[#1a1f29] rounded-full" />
          </div>
          <div>
            <div className="flex items-center gap-1.5">
              <span className="font-bold text-sm text-white group-hover:text-[#fd267d] transition-colors">
                {userProfile.name}
              </span>
              <CheckCircle2 className="w-3.5 h-3.5 text-blue-400 fill-blue-400/20" />
            </div>
            <span className="text-xs text-gray-400">{userProfile.species} • {userProfile.breed}</span>
          </div>
        </button>

        {/* Tinder Gold badge button */}
        <button
          onClick={onOpenGoldModal}
          className="flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-500/20 text-amber-400 hover:bg-amber-500/30 border border-amber-500/40 text-xs font-semibold transition-all hover:scale-105"
        >
          <Crown className="w-3.5 h-3.5" />
          <span>VIP</span>
        </button>
      </div>

      {/* Tabs: Matches vs Messages */}
      <div className="flex border-b border-white/10 text-sm font-semibold">
        <button
          onClick={() => setActiveTab('matches')}
          className={`flex-1 py-3 flex items-center justify-center gap-2 border-b-2 transition-colors ${
            activeTab === 'matches'
              ? 'border-[#fd267d] text-white'
              : 'border-transparent text-gray-400 hover:text-gray-200'
          }`}
        >
          <Flame className={`w-4 h-4 ${activeTab === 'matches' ? 'text-[#fd267d]' : ''}`} />
          <span>Matches ({matches.length})</span>
        </button>

        <button
          onClick={() => setActiveTab('messages')}
          className={`flex-1 py-3 flex items-center justify-center gap-2 border-b-2 transition-colors ${
            activeTab === 'messages'
              ? 'border-[#fd267d] text-white'
              : 'border-transparent text-gray-400 hover:text-gray-200'
          }`}
        >
          <MessageCircle className={`w-4 h-4 ${activeTab === 'messages' ? 'text-[#fd267d]' : ''}`} />
          <span>Messages</span>
          {conversations.some(c => c.unread) && (
            <span className="w-2 h-2 rounded-full bg-[#fd267d]" />
          )}
        </button>
      </div>

      {/* Search match */}
      <div className="p-3 border-b border-white/5">
        <div className="relative">
          <Search className="w-4 h-4 text-gray-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search matches or species..."
            className="w-full pl-9 pr-3 py-1.5 bg-white/5 hover:bg-white/10 focus:bg-white/10 rounded-full text-xs text-white placeholder-gray-500 border border-white/5 focus:border-[#fd267d] outline-none transition-colors"
          />
        </div>
      </div>

      {/* Content Area */}
      <div className="flex-1 overflow-y-auto p-3 space-y-4">
        {activeTab === 'matches' ? (
          <div>
            {/* Likes You / Gold Preview */}
            <div 
              onClick={onOpenGoldModal}
              className="mb-4 p-3 rounded-2xl bg-gradient-to-r from-amber-500/10 via-amber-600/10 to-yellow-500/10 border border-amber-500/30 cursor-pointer hover:border-amber-400 transition-all group"
            >
              <div className="flex items-center justify-between mb-2">
                <div className="flex items-center gap-2">
                  <div className="w-6 h-6 rounded-full bg-amber-500/30 flex items-center justify-center text-amber-300">
                    <Crown className="w-3.5 h-3.5" />
                  </div>
                  <span className="text-xs font-bold text-amber-300">Who Liked You ({likedCount})</span>
                </div>
                <ChevronRight className="w-4 h-4 text-amber-400 group-hover:translate-x-1 transition-transform" />
              </div>
              <p className="text-[11px] text-gray-300">
                {likedCount} cute animals secretly swiped right on you! Tap to reveal.
              </p>
            </div>

            {/* Match Grid */}
            <div className="text-xs font-bold text-gray-400 uppercase tracking-wider mb-2">
              New Connections
            </div>

            {filteredMatches.length === 0 ? (
              <div className="text-center py-12 px-4">
                <div className="w-14 h-14 mx-auto mb-3 rounded-full bg-white/5 flex items-center justify-center text-2xl animate-bounce-subtle">
                  🎾
                </div>
                <h4 className="text-sm font-semibold text-white mb-1">No matches yet!</h4>
                <p className="text-xs text-gray-400">
                  Swipe right on profiles to make new furry friends!
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-3 gap-2.5">
                {filteredMatches.map((pet) => {
                  const isSelected = activeChatPetId === pet.id;
                  return (
                    <button
                      key={pet.id}
                      onClick={() => onSelectChat(pet.id)}
                      className={`relative group flex flex-col items-center rounded-xl p-1.5 text-center transition-all ${
                        isSelected 
                          ? 'bg-white/15 ring-2 ring-[#fd267d]' 
                          : 'hover:bg-white/10'
                      }`}
                    >
                      <div className="relative w-16 h-16 sm:w-20 sm:h-20 rounded-2xl overflow-hidden shadow-md">
                        <img 
                          src={pet.photos[0]} 
                          alt={pet.name}
                          className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                        />
                        {pet.verified && (
                          <div className="absolute top-1 right-1 bg-blue-500 rounded-full p-0.5">
                            <CheckCircle2 className="w-2.5 h-2.5 text-white" />
                          </div>
                        )}
                        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent opacity-90" />
                        <span className="absolute bottom-1 left-1.5 right-1.5 text-[11px] font-bold text-white truncate text-left">
                          {pet.name}, {pet.age}
                        </span>
                      </div>
                      <span className="text-[10px] text-gray-400 truncate w-full mt-1">
                        {pet.species}
                      </span>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        ) : (
          /* Messages list */
          <div className="space-y-1">
            {conversations.length === 0 ? (
              <div className="text-center py-12 px-4">
                <div className="w-14 h-14 mx-auto mb-3 rounded-full bg-white/5 flex items-center justify-center text-2xl">
                  💬
                </div>
                <h4 className="text-sm font-semibold text-white mb-1">No chats yet</h4>
                <p className="text-xs text-gray-400">
                  When you match with someone, you can bark and message each other here!
                </p>
              </div>
            ) : (
              conversations.map((conv) => {
                const pet = matches.find(m => m.id === conv.petId);
                if (!pet) return null;
                const isSelected = activeChatPetId === pet.id;
                const lastMsg = conv.messages[conv.messages.length - 1];

                return (
                  <button
                    key={pet.id}
                    onClick={() => onSelectChat(pet.id)}
                    className={`w-full flex items-center gap-3 p-2.5 rounded-xl text-left transition-colors ${
                      isSelected
                        ? 'bg-[#fd267d]/20 border border-[#fd267d]/40'
                        : 'hover:bg-white/5 border border-transparent'
                    }`}
                  >
                    <div className="relative flex-shrink-0">
                      <img
                        src={pet.photos[0]}
                        alt={pet.name}
                        className="w-12 h-12 rounded-full object-cover"
                      />
                      <span className="absolute bottom-0 right-0 w-3 h-3 rounded-full bg-green-500 border-2 border-[#161a22]" />
                    </div>

                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between mb-0.5">
                        <span className="font-bold text-sm text-white truncate">
                          {pet.name}
                        </span>
                        <span className="text-[10px] text-gray-400">
                          {lastMsg ? lastMsg.time : 'Just now'}
                        </span>
                      </div>
                      <p className={`text-xs truncate ${conv.unread ? 'font-semibold text-white' : 'text-gray-400'}`}>
                        {lastMsg ? (lastMsg.fromMe ? `You: ${lastMsg.text}` : lastMsg.text) : 'Say hi! 🐾'}
                      </p>
                    </div>

                    {conv.unread && (
                      <div className="w-2.5 h-2.5 rounded-full bg-[#fd267d] flex-shrink-0" />
                    )}
                  </button>
                );
              })
            )}
          </div>
        )}
      </div>

      {/* Safety & Animal Dating Tips Footer */}
      <div className="p-3 border-t border-white/10 bg-[#13161c] flex items-center justify-between text-[11px] text-gray-400">
        <div className="flex items-center gap-1.5">
          <ShieldCheck className="w-4 h-4 text-emerald-400" />
          <span>Central Bark Safety Center</span>
        </div>
        <span className="hover:text-white cursor-pointer transition-colors">Rules 🐾</span>
      </div>
    </aside>
  );
}
