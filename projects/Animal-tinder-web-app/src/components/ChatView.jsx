import React, { useState, useRef, useEffect } from 'react';
import { 
  Send, 
  ChevronLeft, 
  Info, 
  Phone, 
  Video, 
  MoreVertical, 
  Smile, 
  CheckCheck,
  Sparkles,
  Heart,
  Bone
} from 'lucide-react';
import { playSound } from '../utils/sound';

export default function ChatView({
  pet,
  messages,
  onSendMessage,
  onBack,
  onOpenInfo,
  onUnmatch,
  soundEnabled
}) {
  const [inputText, setInputText] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [showOptionsMenu, setShowOptionsMenu] = useState(false);
  const [callAlert, setCallAlert] = useState(null);
  const messagesEndRef = useRef(null);
  const replyTimersRef = useRef(new Set());

  useEffect(() => () => {
    replyTimersRef.current.forEach((timer) => clearTimeout(timer));
    replyTimersRef.current.clear();
  }, [pet.id]);

  // Auto-scroll on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isTyping]);

  const handleSend = (e) => {
    e?.preventDefault();
    if (!inputText.trim()) return;

    const userText = inputText.trim();
    setInputText('');
    
    if (soundEnabled) playSound('message');
    onSendMessage(pet.id, userText, true);

    // Simulate pet replying with typing indicator
    triggerPetReply();
  };

  const triggerPetReply = () => {
    setIsTyping(true);
    const delay = 1200 + Math.random() * 1200;

    const timer = setTimeout(() => {
      replyTimersRef.current.delete(timer);
      setIsTyping(false);
      const possibleReplies = pet.replies || [
        "Woof woof! That sounds pawsome! 🐾",
        "Purrr... you have my full attention.",
        "*wags tail enthusiastically*",
        "Can we get treats first?"
      ];
      const randomReply = possibleReplies[Math.floor(Math.random() * possibleReplies.length)];

      if (soundEnabled) playSound('message');
      onSendMessage(pet.id, randomReply, false);
    }, delay);
    replyTimersRef.current.add(timer);
  };

  const handleQuickAction = (actionText, customReply) => {
    if (soundEnabled) playSound('message');
    onSendMessage(pet.id, actionText, true);

    setIsTyping(true);
    const timer = setTimeout(() => {
      replyTimersRef.current.delete(timer);
      setIsTyping(false);
      if (soundEnabled) playSound('message');
      onSendMessage(pet.id, customReply, false);
    }, 1400);
    replyTimersRef.current.add(timer);
  };

  const triggerCallJoke = (type) => {
    setCallAlert(
      type === 'video' 
        ? `${pet.name} cannot join Video Bark right now—busy taking a 4-hour sunbeam nap! ☀️🐾` 
        : `Calling ${pet.name}... *ring ring* "Woof! Please leave a treat after the beep!" 📞🐶`
    );
    setTimeout(() => setCallAlert(null), 3500);
  };

  return (
    <div className="flex-1 flex flex-col h-full bg-[#111418] relative select-none">
      {/* Call Joke Alert banner */}
      {callAlert && (
        <div className="absolute top-16 left-4 right-4 z-40 p-3 rounded-2xl bg-[#fd267d] text-white text-xs font-semibold shadow-xl text-center animate-in slide-in-from-top duration-300">
          {callAlert}
        </div>
      )}

      {/* Header */}
      <div className="h-16 px-4 bg-[#181c24] border-b border-white/10 flex items-center justify-between z-20">
        <div className="flex items-center gap-3">
          <button
            onClick={onBack}
            className="p-1 rounded-full text-gray-400 hover:text-white hover:bg-white/10 transition-colors md:hidden"
            title="Back to matches"
          >
            <ChevronLeft className="w-6 h-6" />
          </button>

          <div 
            onClick={() => onOpenInfo(pet)}
            className="flex items-center gap-3 cursor-pointer group"
          >
            <div className="relative">
              <img
                src={pet.photos[0]}
                alt={pet.name}
                className="w-10 h-10 rounded-full object-cover border-2 border-[#fd267d]"
              />
              <span className="absolute bottom-0 right-0 w-2.5 h-2.5 rounded-full bg-green-500 border-2 border-[#181c24]" />
            </div>

            <div>
              <div className="flex items-center gap-1">
                <span className="font-bold text-sm text-white group-hover:text-[#fd267d] transition-colors">
                  {pet.name}
                </span>
                <span className="text-xs text-gray-400">• {pet.age}</span>
              </div>
              <span className="text-[11px] text-green-400 block -mt-0.5">
                Active in {pet.location}
              </span>
            </div>
          </div>
        </div>

        {/* Action icons */}
        <div className="flex items-center gap-1 sm:gap-2">
          <button
            onClick={() => triggerCallJoke('audio')}
            className="p-2 rounded-full text-gray-400 hover:text-white hover:bg-white/10 transition-colors"
            title="Bark Call"
          >
            <Phone className="w-4 h-4" />
          </button>

          <button
            onClick={() => triggerCallJoke('video')}
            className="p-2 rounded-full text-gray-400 hover:text-white hover:bg-white/10 transition-colors"
            title="Video Bark"
          >
            <Video className="w-4 h-4" />
          </button>

          <button
            onClick={() => onOpenInfo(pet)}
            className="p-2 rounded-full text-gray-400 hover:text-white hover:bg-white/10 transition-colors"
            title="Profile details"
          >
            <Info className="w-4 h-4" />
          </button>

          {/* Options Dropdown */}
          <div className="relative">
            <button
              onClick={() => setShowOptionsMenu(!showOptionsMenu)}
              className="p-2 rounded-full text-gray-400 hover:text-white hover:bg-white/10 transition-colors"
            >
              <MoreVertical className="w-4 h-4" />
            </button>

            {showOptionsMenu && (
              <div className="absolute right-0 top-10 w-44 bg-[#212631] border border-white/10 rounded-xl shadow-2xl py-1 z-30">
                <button
                  onClick={() => {
                    setShowOptionsMenu(false);
                    onOpenInfo(pet);
                  }}
                  className="w-full px-4 py-2 text-left text-xs text-gray-200 hover:bg-white/5"
                >
                  View Pet Profile
                </button>
                <button
                  onClick={() => {
                    setShowOptionsMenu(false);
                    onUnmatch(pet.id);
                  }}
                  className="w-full px-4 py-2 text-left text-xs text-red-400 hover:bg-red-500/10"
                >
                  Unmatch {pet.name}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Messages Stream */}
      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {/* Match Announcement card */}
        <div className="text-center my-4">
          <div className="inline-block p-4 rounded-2xl bg-white/5 border border-white/10 max-w-sm">
            <p className="text-xs text-gray-400">
              You matched with <span className="text-white font-semibold">{pet.name}</span>!
            </p>
            <p className="text-[11px] text-gray-500 mt-1">
              {pet.bio.slice(0, 70)}...
            </p>
          </div>
        </div>

        {/* Message items */}
        {messages.map((msg, index) => (
          <div
            key={index}
            className={`flex items-end gap-2 ${msg.fromMe ? 'justify-end' : 'justify-start'}`}
          >
            {!msg.fromMe && (
              <img
                src={pet.photos[0]}
                alt={pet.name}
                className="w-7 h-7 rounded-full object-cover flex-shrink-0 mb-1"
              />
            )}

            <div className={`max-w-[75%] sm:max-w-md rounded-2xl px-4 py-2.5 text-sm ${
              msg.fromMe
                ? 'bg-tinder-gradient text-white rounded-br-xs shadow-md'
                : 'bg-[#212631] text-gray-100 border border-white/5 rounded-bl-xs'
            }`}>
              <p className="leading-relaxed break-words">{msg.text}</p>
              <div className={`text-[10px] mt-1 flex items-center gap-1 ${
                msg.fromMe ? 'text-white/70 justify-end' : 'text-gray-400'
              }`}>
                <span>{msg.time || 'Just now'}</span>
                {msg.fromMe && <CheckCheck className="w-3 h-3 text-white/90" />}
              </div>
            </div>
          </div>
        ))}

        {/* Typing indicator */}
        {isTyping && (
          <div className="flex items-center gap-2 text-xs text-gray-400 italic py-1">
            <img
              src={pet.photos[0]}
              alt={pet.name}
              className="w-6 h-6 rounded-full object-cover"
            />
            <div className="flex items-center gap-1 px-3 py-2 rounded-2xl bg-[#212631] border border-white/5">
              <span className="w-1.5 h-1.5 bg-[#fd267d] rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
              <span className="w-1.5 h-1.5 bg-[#fd267d] rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
              <span className="w-1.5 h-1.5 bg-[#fd267d] rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
            </div>
            <span>{pet.name} is typing... 🐾</span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Quick Treat / Interactive Reaction Toolbar */}
      <div className="px-4 py-2 bg-[#161a22] border-t border-white/5 flex items-center gap-2 overflow-x-auto">
        <span className="text-[11px] text-gray-500 font-semibold whitespace-nowrap">
          Quick Treats:
        </span>
        <button
          onClick={() => handleQuickAction("🦴 *Gives yummy bone treat*", "CHOMP CHOMP! Wow that's the good stuff! 🦴❤️")}
          className="text-xs px-2.5 py-1 rounded-full bg-white/5 hover:bg-white/10 border border-white/10 text-gray-200 whitespace-nowrap flex items-center gap-1 transition-colors"
        >
          <span>🦴 Bone</span>
        </button>
        <button
          onClick={() => handleQuickAction("🎾 *Throws tennis ball across the yard*", "*Sprints at Mach 5* I GOT IT!! I GOT IT!! 🎾🏃💨")}
          className="text-xs px-2.5 py-1 rounded-full bg-white/5 hover:bg-white/10 border border-white/10 text-gray-200 whitespace-nowrap flex items-center gap-1 transition-colors"
        >
          <span>🎾 Throw Ball</span>
        </button>
        <button
          onClick={() => handleQuickAction("🐟 *Hands over fresh salmon snack*", "OM NOM NOM! A culinary masterpiece! 🐟✨")}
          className="text-xs px-2.5 py-1 rounded-full bg-white/5 hover:bg-white/10 border border-white/10 text-gray-200 whitespace-nowrap flex items-center gap-1 transition-colors"
        >
          <span>🐟 Salmon</span>
        </button>
        <button
          onClick={() => handleQuickAction("🐾 *Gives gentle belly rubs*", "*Kicks back leg in pure bliss* Oh yes that is the exact spot! 🐾💖")}
          className="text-xs px-2.5 py-1 rounded-full bg-white/5 hover:bg-white/10 border border-white/10 text-gray-200 whitespace-nowrap flex items-center gap-1 transition-colors"
        >
          <span>🐾 Belly Rub</span>
        </button>
      </div>

      {/* Input bar */}
      <div className="p-3 sm:p-4 bg-[#181c24] border-t border-white/10">
        <form onSubmit={handleSend} className="flex items-center gap-2">
          <div className="flex-1 relative flex items-center">
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder={`Send a bark or message to ${pet.name}...`}
              className="w-full py-3 pl-4 pr-10 rounded-full bg-white/5 border border-white/10 text-white placeholder-gray-500 text-sm focus:outline-none focus:border-[#fd267d] transition-colors"
            />
            <button
              type="button"
              onClick={() => setInputText(prev => prev + ' 🐾')}
              className="absolute right-3 text-gray-400 hover:text-white transition-colors"
              title="Add paw emoji"
            >
              <Smile className="w-5 h-5" />
            </button>
          </div>

          <button
            type="submit"
            disabled={!inputText.trim()}
            className={`w-11 h-11 rounded-full flex items-center justify-center transition-all shadow-md ${
              inputText.trim()
                ? 'bg-tinder-gradient text-white hover:scale-105 active:scale-95'
                : 'bg-white/5 text-gray-600 cursor-not-allowed'
            }`}
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  );
}
