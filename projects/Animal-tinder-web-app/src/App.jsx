import React, { useState, useEffect, useMemo } from 'react';
import Navbar from './components/Navbar';
import Sidebar from './components/Sidebar';
import SwipeDeck from './components/SwipeDeck';
import ChatView from './components/ChatView';
import ProfileDetailModal from './components/ProfileDetailModal';
import MatchModal from './components/MatchModal';
import FilterModal from './components/FilterModal';
import ProfileEditModal from './components/ProfileEditModal';
import PassportModal from './components/PassportModal';
import GoldModal from './components/GoldModal';

import { ANIMAL_PROFILES, INITIAL_USER_PROFILE } from './data/animals';
import { playSound } from './utils/sound';

function readStoredValue(key, fallback, validate = () => true) {
  try {
    const saved = localStorage.getItem(key);
    if (!saved) return fallback;
    const parsed = JSON.parse(saved);
    return validate(parsed) ? parsed : fallback;
  } catch {
    localStorage.removeItem(key);
    return fallback;
  }
}

export default function App() {
  // 1. User Profile State (persisted in localStorage)
  const [userProfile, setUserProfile] = useState(() => {
    return readStoredValue('pawsr_user_profile', INITIAL_USER_PROFILE, (value) => (
      value && typeof value === 'object' && typeof value.name === 'string' && Array.isArray(value.photos)
    ));
  });

  // 2. Sound setting
  const [soundEnabled, setSoundEnabled] = useState(true);

  // 3. Location / Passport
  const [currentLocation, setCurrentLocation] = useState("Central Bark, NY");

  // 4. Discovery Filters
  const [filters, setFilters] = useState({
    species: 'All',
    maxDistance: 25,
    maxAge: 10,
    verifiedOnly: false
  });

  // 5. Deck & Swipe State
  const [swipedPets, setSwipedPets] = useState(() => {
    return readStoredValue('pawsr_swiped_ids', [], Array.isArray);
  });

  const [swipeHistory, setSwipeHistory] = useState([]);

  // 6. Matches & Conversations
  const [matches, setMatches] = useState(() => {
    const saved = readStoredValue('pawsr_matches', null, Array.isArray);
    if (saved) return saved;
    // Starter matches
    return [ANIMAL_PROFILES[0], ANIMAL_PROFILES[1]]; // Luna & Milo
  });

  const [conversations, setConversations] = useState(() => {
    const saved = readStoredValue('pawsr_conversations', null, Array.isArray);
    if (saved) return saved;
    return [
      {
        petId: "pet_1", // Luna
        unread: true,
        messages: [
          { text: "I see you have good taste. What's your stance on 3 AM sprinting sessions?", fromMe: false, time: "10:14 AM" }
        ]
      },
      {
        petId: "pet_2", // Milo
        unread: false,
        messages: [
          { text: "Hey!! Did someone say park date?! I can do 15 butt wiggles per second! 🐶💨", fromMe: false, time: "Yesterday" },
          { text: "Hey Milo! Let's do it! 🐾", fromMe: true, time: "Yesterday" }
        ]
      }
    ];
  });

  // 7. Active UI States
  const [activeChatPetId, setActiveChatPetId] = useState(null);
  const [mobileView, setMobileView] = useState('deck'); // 'deck' | 'sidebar' | 'chat'
  const [inspectingPet, setInspectingPet] = useState(null);
  const [celebrationMatch, setCelebrationMatch] = useState(null);

  // 8. Modals
  const [filterModalOpen, setFilterModalOpen] = useState(false);
  const [profileModalOpen, setProfileModalOpen] = useState(false);
  const [passportModalOpen, setPassportModalOpen] = useState(false);
  const [goldModalOpen, setGoldModalOpen] = useState(false);

  // 9. Boost state
  const [boostActive, setBoostActive] = useState(false);
  const [boostTimer, setBoostTimer] = useState(30);

  // Sync to localStorage
  useEffect(() => {
    localStorage.setItem('pawsr_user_profile', JSON.stringify(userProfile));
  }, [userProfile]);

  useEffect(() => {
    localStorage.setItem('pawsr_matches', JSON.stringify(matches));
  }, [matches]);

  useEffect(() => {
    localStorage.setItem('pawsr_conversations', JSON.stringify(conversations));
  }, [conversations]);

  useEffect(() => {
    localStorage.setItem('pawsr_swiped_ids', JSON.stringify(swipedPets));
  }, [swipedPets]);

  // Handle boost timer countdown
  useEffect(() => {
    let interval = null;
    if (boostActive && boostTimer > 0) {
      interval = setInterval(() => {
        setBoostTimer((prev) => prev - 1);
      }, 1000);
    } else if (boostTimer === 0) {
      setBoostActive(false);
      setBoostTimer(30);
    }
    return () => clearInterval(interval);
  }, [boostActive, boostTimer]);

  const handleActivateBoost = () => {
    if (boostActive) return;
    setBoostActive(true);
    setBoostTimer(30);
    if (soundEnabled) playSound('boost');
  };

  // Filtered Cards Deck
  const availableDeck = useMemo(() => {
    return ANIMAL_PROFILES.filter((pet) => {
      // Don't show if already swiped in current cycle
      if (swipedPets.includes(pet.id)) return false;

      // Filter by species
      if (filters.species !== 'All') {
        if (filters.species === 'Exotic') {
          if (['Dog', 'Cat', 'Bunny'].includes(pet.species)) return false;
        } else if (pet.species !== filters.species) {
          return false;
        }
      }

      // Filter by distance
      if (pet.distance > filters.maxDistance) return false;

      // Filter by age
      if (pet.age > filters.maxAge) return false;

      // Filter by verified
      if (filters.verifiedOnly && !pet.verified) return false;

      return true;
    });
  }, [swipedPets, filters]);

  const currentPet = availableDeck[0] || null;
  const nextPet = availableDeck[1] || null;

  // Handle Swipe (Right = Like, Left = Nope, Up = SuperLike)
  const handleSwipe = (direction) => {
    if (!currentPet) return;

    const pet = currentPet;
    setSwipedPets((prev) => [...prev, pet.id]);
    setSwipeHistory((prev) => [...prev, { pet, direction }]);

    if (direction === 'right' || direction === 'up') {
      // Check if it leads to a match (high probability for fun)
      const shouldMatch = Math.random() < (pet.autoMatchProbability || 0.85);

      if (shouldMatch) {
        // Add to matches if not already
        if (!matches.some((m) => m.id === pet.id)) {
          const updatedMatches = [pet, ...matches];
          setMatches(updatedMatches);

          // Add to conversations with pet's initial greeting
          const initialMsg = pet.initialMessage || "Woof! Happy we matched! 🐾";
          setConversations((prev) => [
            {
              petId: pet.id,
              unread: true,
              messages: [{ text: initialMsg, fromMe: false, time: 'Just now' }]
            },
            ...prev
          ]);
        }

        // Show Match celebration modal
        setTimeout(() => {
          setCelebrationMatch(pet);
        }, 150);
      }
    }
  };

  // Handle Rewind
  const handleRewind = () => {
    if (swipeHistory.length === 0) return;

    const lastAction = swipeHistory[swipeHistory.length - 1];
    setSwipeHistory((prev) => prev.slice(0, -1));
    setSwipedPets((prev) => prev.filter((id) => id !== lastAction.pet.id));

    if (soundEnabled) playSound('nope');
  };

  // Handle Send Message in Chat
  const handleSendMessage = (petId, text, fromMe = true) => {
    const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    
    setConversations((prev) => {
      const existing = prev.find((c) => c.petId === petId);
      if (existing) {
        return prev.map((c) => {
          if (c.petId === petId) {
            return {
              ...c,
              unread: !fromMe,
              messages: [...c.messages, { text, fromMe, time: timeStr }]
            };
          }
          return c;
        });
      } else {
        return [
          {
            petId,
            unread: !fromMe,
            messages: [{ text, fromMe, time: timeStr }]
          },
          ...prev
        ];
      }
    });
  };

  // Instant match from Gold modal
  const handleInstantMatch = (pet) => {
    if (!matches.some((m) => m.id === pet.id)) {
      setMatches((prev) => [pet, ...prev]);
      const initialMsg = pet.initialMessage || "Yay! We're connected! 🐾";
      setConversations((prev) => [
        {
          petId: pet.id,
          unread: true,
          messages: [{ text: initialMsg, fromMe: false, time: 'Just now' }]
        },
        ...prev
      ]);
    }
    setCelebrationMatch(pet);
  };

  // Unmatch a pet
  const handleUnmatch = (petId) => {
    setMatches((prev) => prev.filter((m) => m.id !== petId));
    setConversations((prev) => prev.filter((c) => c.petId !== petId));
    if (activeChatPetId === petId) {
      setActiveChatPetId(null);
      setMobileView('deck');
    }
  };

  // Reset all swiped cards
  const handleResetDeck = () => {
    setSwipedPets([]);
    setSwipeHistory([]);
    if (soundEnabled) playSound('superlike');
  };

  const activeChatPet = matches.find((m) => m.id === activeChatPetId) || null;
  const activeConversation = conversations.find((c) => c.petId === activeChatPetId);

  return (
    <div className="h-screen w-screen flex flex-col bg-[#0f1115] text-white overflow-hidden select-none">
      {/* Top Navbar */}
      <Navbar
        soundEnabled={soundEnabled}
        setSoundEnabled={setSoundEnabled}
        boostActive={boostActive}
        onActivateBoost={handleActivateBoost}
        boostTimer={boostTimer}
        onOpenSettings={() => setFilterModalOpen(true)}
        onOpenProfile={() => setProfileModalOpen(true)}
        onOpenPassport={() => setPassportModalOpen(true)}
        currentLocation={currentLocation}
        onResetDeck={handleResetDeck}
      />

      {/* Mobile top view switcher */}
      <div className="md:hidden flex border-b border-white/10 bg-[#161a22] text-xs font-bold">
        <button
          onClick={() => {
            setActiveChatPetId(null);
            setMobileView('deck');
          }}
          className={`flex-1 py-3 text-center border-b-2 transition-colors ${
            mobileView === 'deck' ? 'border-[#fd267d] text-white' : 'border-transparent text-gray-400'
          }`}
        >
          🔥 Explore & Swipe
        </button>
        <button
          onClick={() => setMobileView('sidebar')}
          className={`flex-1 py-3 text-center border-b-2 transition-colors relative ${
            mobileView !== 'deck' ? 'border-[#fd267d] text-white' : 'border-transparent text-gray-400'
          }`}
        >
          💬 Matches & Chats ({matches.length})
          {conversations.some((c) => c.unread) && (
            <span className="inline-block w-2 h-2 ml-1 rounded-full bg-[#fd267d]" />
          )}
        </button>
      </div>

      {/* Main Content Area: Sidebar + Deck/Chat */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* Left Sidebar (Always visible on md+, toggled on mobile) */}
        <div className={`h-full ${mobileView === 'sidebar' ? 'w-full block' : 'hidden md:block'}`}>
          <Sidebar
            userProfile={userProfile}
            matches={matches}
            conversations={conversations}
            activeChatPetId={activeChatPetId}
            onSelectChat={(petId) => {
              setActiveChatPetId(petId);
              setMobileView('chat');
              // Mark conversation as read
              setConversations((prev) =>
                prev.map((c) => (c.petId === petId ? { ...c, unread: false } : c))
              );
            }}
            onOpenProfile={() => setProfileModalOpen(true)}
            onOpenGoldModal={() => setGoldModalOpen(true)}
            likedCount={ANIMAL_PROFILES.length - matches.length}
          />
        </div>

        {/* Right Main Panel (Deck or Active Chat) */}
        <main className={`flex-1 h-full flex flex-col bg-[#101319] ${mobileView === 'sidebar' ? 'hidden md:flex' : 'flex'}`}>
          {activeChatPet ? (
            <ChatView
              pet={activeChatPet}
              messages={activeConversation?.messages || []}
              onSendMessage={handleSendMessage}
              onBack={() => {
                setActiveChatPetId(null);
                setMobileView('sidebar');
              }}
              onOpenInfo={(pet) => setInspectingPet(pet)}
              onUnmatch={handleUnmatch}
              soundEnabled={soundEnabled}
            />
          ) : (
            <SwipeDeck
              currentPet={currentPet}
              nextPet={nextPet}
              onSwipe={handleSwipe}
              onRewind={handleRewind}
              canRewind={swipeHistory.length > 0}
              onOpenInfo={(pet) => setInspectingPet(pet)}
              onActivateBoost={handleActivateBoost}
              boostActive={boostActive}
              soundEnabled={soundEnabled}
              onEmptyRefresh={handleResetDeck}
            />
          )}
        </main>
      </div>

      {/* MODALS */}
      {/* 1. Full Profile Detail Sheet */}
      {inspectingPet && (
        <ProfileDetailModal
          pet={inspectingPet}
          onClose={() => setInspectingPet(null)}
          onSwipe={(direction) => {
            setInspectingPet(null);
            handleSwipe(direction);
          }}
          soundEnabled={soundEnabled}
        />
      )}

      {/* 2. Match Celebration Modal */}
      {celebrationMatch && (
        <MatchModal
          matchPet={celebrationMatch}
          userProfile={userProfile}
          onClose={() => setCelebrationMatch(null)}
          onSendMessage={(petId, text) => {
            setCelebrationMatch(null);
            handleSendMessage(petId, text, true);
            setActiveChatPetId(petId);
            setMobileView('chat');
          }}
          soundEnabled={soundEnabled}
        />
      )}

      {/* 3. Discovery Filter Settings Modal */}
      <FilterModal
        isOpen={filterModalOpen}
        onClose={() => setFilterModalOpen(false)}
        filters={filters}
        setFilters={setFilters}
        onResetFilters={() => {
          setFilters({
            species: 'All',
            maxDistance: 25,
            maxAge: 10,
            verifiedOnly: false
          });
        }}
      />

      {/* 4. Profile Editor Modal */}
      <ProfileEditModal
        isOpen={profileModalOpen}
        onClose={() => setProfileModalOpen(false)}
        userProfile={userProfile}
        onSaveProfile={(updated) => setUserProfile(updated)}
      />

      {/* 5. Animal Passport Modal */}
      <PassportModal
        isOpen={passportModalOpen}
        onClose={() => setPassportModalOpen(false)}
        currentLocation={currentLocation}
        onSelectLocation={(loc) => setCurrentLocation(loc)}
        soundEnabled={soundEnabled}
      />

      {/* 6. Tinder Gold / VIP Modal */}
      <GoldModal
        isOpen={goldModalOpen}
        onClose={() => setGoldModalOpen(false)}
        allPets={ANIMAL_PROFILES}
        matches={matches}
        onInstantMatch={(pet) => {
          handleInstantMatch(pet);
        }}
        soundEnabled={soundEnabled}
      />
    </div>
  );
}
