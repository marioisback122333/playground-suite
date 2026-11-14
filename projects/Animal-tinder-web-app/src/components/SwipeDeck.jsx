import React, { useState, useRef, useEffect, useCallback } from 'react';
import { 
  Heart, 
  X, 
  Star, 
  RotateCcw, 
  Zap, 
  Info, 
  MapPin, 
  CheckCircle2, 
  Music, 
  Sparkles,
  ChevronLeft,
  ChevronRight,
  Flame
} from 'lucide-react';
import { playSound } from '../utils/sound';
import { preloadPetImages } from '../utils/imagePreloader';

export default function SwipeDeck({
  currentPet,
  nextPet,
  onSwipe,
  onRewind,
  canRewind,
  onOpenInfo,
  onActivateBoost,
  boostActive,
  soundEnabled,
  onEmptyRefresh
}) {
  const [currentPhotoIndex, setCurrentPhotoIndex] = useState(0);
  const [dragOffset, setDragOffset] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [swipeExitDirection, setSwipeExitDirection] = useState(null); // 'left' | 'right' | 'up' | null

  const startPos = useRef({ x: 0, y: 0 });
  const dragOffsetRef = useRef({ x: 0, y: 0 });
  const dragStartTime = useRef(0);
  const cardRef = useRef(null);
  const swipeTimerRef = useRef(null);

  // Preload photos for snappy transitions
  useEffect(() => {
    preloadPetImages([currentPet, nextPet]);
  }, [currentPet, nextPet]);

  // Reset card state when current pet changes
  useEffect(() => {
    setCurrentPhotoIndex(0);
    setDragOffset({ x: 0, y: 0 });
    dragOffsetRef.current = { x: 0, y: 0 };
    setSwipeExitDirection(null);
    setIsDragging(false);
  }, [currentPet?.id]);

  useEffect(() => () => {
    if (swipeTimerRef.current) clearTimeout(swipeTimerRef.current);
  }, []);

  const nextPhoto = useCallback(() => {
    if (!currentPet || !currentPet.photos?.length) return;
    setCurrentPhotoIndex((prev) => (prev + 1) % currentPet.photos.length);
  }, [currentPet]);

  const prevPhoto = useCallback(() => {
    if (!currentPet || !currentPet.photos?.length) return;
    setCurrentPhotoIndex((prev) => (prev - 1 + currentPet.photos.length) % currentPet.photos.length);
  }, [currentPet]);

  const triggerSwipe = useCallback((direction) => {
    if (!currentPet || swipeExitDirection) return;

    setSwipeExitDirection(direction);

    if (soundEnabled) {
      if (direction === 'right') playSound('like');
      else if (direction === 'left') playSound('nope');
      else if (direction === 'up') playSound('superlike');
    }

    // Snappy, realistic exit animation timing (220ms)
    swipeTimerRef.current = setTimeout(() => {
      swipeTimerRef.current = null;
      onSwipe(direction);
    }, 220);
  }, [currentPet, swipeExitDirection, soundEnabled, onSwipe]);

  // Keyboard navigation
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (['INPUT', 'TEXTAREA'].includes(e.target.tagName)) return;
      if (!currentPet) return;

      if (e.key === 'ArrowLeft') {
        e.preventDefault();
        triggerSwipe('left');
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        triggerSwipe('right');
      } else if (e.key === 'ArrowUp' || e.key === 'Enter') {
        e.preventDefault();
        triggerSwipe('up');
      } else if (e.key === 'ArrowDown' || e.key.toLowerCase() === 'i') {
        e.preventDefault();
        onOpenInfo(currentPet);
      } else if (e.key === ' ' || e.code === 'Space') {
        e.preventDefault();
        nextPhoto();
      } else if (e.key.toLowerCase() === 'z' || e.key === 'Backspace') {
        e.preventDefault();
        if (canRewind) onRewind();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [currentPet, triggerSwipe, nextPhoto, onOpenInfo, canRewind, onRewind]);

  // Pointer event handlers with pointer capture for buttery-smooth drag
  const handlePointerDown = (e) => {
    if (!currentPet || swipeExitDirection) return;
    // Only respond to main click/touch
    if (e.button !== undefined && e.button !== 0) return;

    try {
      e.currentTarget.setPointerCapture(e.pointerId);
    } catch (_) {}

    startPos.current = { x: e.clientX, y: e.clientY };
    dragStartTime.current = Date.now();
    setIsDragging(true);
  };

  const handlePointerMove = (e) => {
    if (!isDragging) return;
    const deltaX = e.clientX - startPos.current.x;
    const deltaY = e.clientY - startPos.current.y;
    const nextOffset = { x: deltaX, y: deltaY };
    dragOffsetRef.current = nextOffset;
    setDragOffset(nextOffset);
  };

  const handlePointerEnd = (e) => {
    if (!isDragging) return;
    try {
      e.currentTarget.releasePointerCapture(e.pointerId);
    } catch (_) {}

    setIsDragging(false);

    const { x: deltaX, y: deltaY } = dragOffsetRef.current;
    const distance = Math.hypot(deltaX, deltaY);
    const elapsed = Date.now() - dragStartTime.current;

    // Check if it was a quick tap/click instead of a drag
    if (distance < 10 && elapsed < 350) {
      setDragOffset({ x: 0, y: 0 });
      dragOffsetRef.current = { x: 0, y: 0 };
      const rect = cardRef.current?.getBoundingClientRect();
      if (rect) {
        const clickRelX = (e.clientX - rect.left) / rect.width;
        if (clickRelX < 0.3) {
          prevPhoto();
        } else if (clickRelX > 0.7) {
          nextPhoto();
        } else {
          onOpenInfo(currentPet);
        }
      }
      return;
    }

    // Velocity / flick detection
    const velocity = distance / Math.max(elapsed, 1);
    const isFlick = velocity > 0.45 && distance > 35;

    // Swipe threshold evaluation
    if ((deltaY < -75 || (isFlick && deltaY < -35)) && Math.abs(deltaX) < 70) {
      triggerSwipe('up');
    } else if (deltaX > 95 || (isFlick && deltaX > 40)) {
      triggerSwipe('right');
    } else if (deltaX < -95 || (isFlick && deltaX < -40)) {
      triggerSwipe('left');
    } else {
      // Revert smoothly to center
      setDragOffset({ x: 0, y: 0 });
      dragOffsetRef.current = { x: 0, y: 0 };
    }
  };

  // Card transform calculations
  let transform = 'translate3d(0, 0, 0) rotate(0deg)';
  let transition = isDragging 
    ? 'none' 
    : 'transform 0.26s cubic-bezier(0.2, 0.8, 0.25, 1)';

  if (swipeExitDirection === 'left') {
    transform = 'translate3d(-140%, 30px, 0) rotate(-24deg)';
    transition = 'transform 0.22s ease-in, opacity 0.2s ease-in';
  } else if (swipeExitDirection === 'right') {
    transform = 'translate3d(140%, 30px, 0) rotate(24deg)';
    transition = 'transform 0.22s ease-in, opacity 0.2s ease-in';
  } else if (swipeExitDirection === 'up') {
    transform = 'translate3d(0, -140%, 0) scale(0.9)';
    transition = 'transform 0.22s ease-in, opacity 0.2s ease-in';
  } else if (isDragging) {
    const rotate = Math.max(Math.min(dragOffset.x * 0.08, 22), -22);
    transform = `translate3d(${dragOffset.x}px, ${dragOffset.y}px, 0) rotate(${rotate}deg)`;
  }

  // Stamp opacities
  const likeOpacity = Math.min(Math.max((dragOffset.x - 15) / 75, 0), 1);
  const nopeOpacity = Math.min(Math.max((-dragOffset.x - 15) / 75, 0), 1);
  const superLikeOpacity = Math.min(Math.max((-dragOffset.y - 15) / 65, 0), 1) * (Math.abs(dragOffset.x) < 65 ? 1 : 0);

  // Background card animation ratio
  const dragDist = Math.hypot(dragOffset.x, dragOffset.y);
  const dragRatio = swipeExitDirection ? 1 : Math.min(dragDist / 120, 1);
  const nextScale = 0.94 + 0.06 * dragRatio;
  const nextTranslateY = 14 - 14 * dragRatio;
  const nextOpacity = 0.7 + 0.3 * dragRatio;

  // Empty state when stack is exhausted
  if (!currentPet) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center p-6 text-center select-none animate-in fade-in duration-300">
        <div className="relative mb-6">
          <div className="w-28 h-28 rounded-3xl bg-tinder-gradient flex items-center justify-center shadow-2xl shadow-[#fd267d]/30 animate-pulse">
            <span className="text-5xl">🐾</span>
          </div>
          <div className="absolute inset-0 rounded-3xl border-2 border-[#fd267d]/40 animate-ping" />
        </div>
        <h3 className="text-2xl font-black text-white mb-2 tracking-tight">
          You've reached the end of the leash!
        </h3>
        <p className="text-gray-400 text-sm max-w-sm mb-6 leading-relaxed">
          You've explored all the adorable pets in your area. Check back later or reshuffle your deck to swipe again!
        </p>
        <div className="flex flex-wrap items-center justify-center gap-3">
          <button
            onClick={onEmptyRefresh}
            className="px-6 py-3 rounded-full bg-tinder-gradient text-white font-bold text-sm shadow-xl shadow-[#fd267d]/30 hover:scale-105 active:scale-95 transition-all flex items-center gap-2 cursor-pointer"
          >
            <RotateCcw className="w-4 h-4" />
            <span>Shuffle & Reload All Pets</span>
          </button>
          {canRewind && (
            <button
              onClick={onRewind}
              className="px-5 py-3 rounded-full bg-white/10 hover:bg-white/15 text-white font-semibold text-sm transition-all cursor-pointer"
            >
              Undo Last Swipe
            </button>
          )}
        </div>
      </div>
    );
  }

  const photos = currentPet.photos || [];
  const currentPhoto = photos[currentPhotoIndex] || photos[0];

  return (
    <div className="flex-1 flex flex-col items-center justify-center p-2 sm:p-4 max-w-md w-full mx-auto select-none relative">
      {/* Card stack container */}
      <div className="relative w-full h-[520px] sm:h-[580px] max-h-[72vh]">
        {/* Next Card underneath preview */}
        {nextPet && (
          <div 
            style={{
              transform: `translate3d(0, ${nextTranslateY}px, 0) scale(${nextScale})`,
              opacity: nextOpacity,
              transition: isDragging ? 'none' : 'transform 0.25s ease-out, opacity 0.25s ease-out'
            }}
            className="absolute inset-0 rounded-3xl overflow-hidden shadow-2xl bg-[#1a1f29] border border-white/10 pointer-events-none will-change-transform z-0"
          >
            <img 
              src={nextPet.photos?.[0]} 
              alt={nextPet.name}
              className="w-full h-full object-cover filter brightness-[0.85]"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/20 to-transparent" />
            <div className="absolute bottom-6 left-6 right-6">
              <span className="text-2xl font-bold text-white tracking-tight drop-shadow-md">
                {nextPet.name}, {nextPet.age}
              </span>
              <p className="text-xs text-gray-300 drop-shadow">{nextPet.species} • {nextPet.breed}</p>
            </div>
          </div>
        )}

        {/* Current Active Swiping Card */}
        <div
          key={currentPet.id}
          ref={cardRef}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerEnd}
          onPointerCancel={handlePointerEnd}
          style={{ 
            transform, 
            transition,
            touchAction: 'none'
          }}
          className="absolute inset-0 rounded-3xl overflow-hidden shadow-2xl bg-[#1a1f29] border border-white/10 cursor-grab active:cursor-grabbing will-change-transform z-10 select-none"
        >
          {/* Main Photo */}
          <img
            src={currentPhoto}
            alt={currentPet.name}
            draggable={false}
            className="w-full h-full object-cover select-none pointer-events-none transform transition-transform duration-300"
          />

          {/* Vignette gradients */}
          <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/15 to-black/35 pointer-events-none" />

          {/* Photo Segment Indicators */}
          {photos.length > 1 && (
            <div className="absolute top-3 left-4 right-4 flex gap-1.5 z-20 pointer-events-none">
              {photos.map((_, idx) => (
                <div
                  key={idx}
                  className="h-1 flex-1 rounded-full overflow-hidden bg-white/30 backdrop-blur-sm"
                >
                  <div 
                    className={`h-full bg-white transition-all duration-200 ${
                      idx === currentPhotoIndex ? 'w-full shadow-sm' : idx < currentPhotoIndex ? 'w-full opacity-60' : 'w-0'
                    }`}
                  />
                </div>
              ))}
            </div>
          )}

          {/* STAMP BADGES */}
          {/* LIKE stamp */}
          <div
            style={{ 
              opacity: swipeExitDirection === 'right' ? 1 : likeOpacity,
              transform: `rotate(-14deg) scale(${0.85 + 0.25 * (swipeExitDirection === 'right' ? 1 : likeOpacity)})`
            }}
            className="absolute top-9 left-6 pointer-events-none z-30 transition-transform duration-75"
          >
            <div className="stamp-badge stamp-like text-2xl sm:text-3xl font-black">
              LIKE 🐾
            </div>
          </div>

          {/* NOPE stamp */}
          <div
            style={{ 
              opacity: swipeExitDirection === 'left' ? 1 : nopeOpacity,
              transform: `rotate(14deg) scale(${0.85 + 0.25 * (swipeExitDirection === 'left' ? 1 : nopeOpacity)})`
            }}
            className="absolute top-9 right-6 pointer-events-none z-30 transition-transform duration-75"
          >
            <div className="stamp-badge stamp-nope text-2xl sm:text-3xl font-black">
              NOPE 😾
            </div>
          </div>

          {/* SUPER LIKE stamp */}
          <div
            style={{ 
              opacity: swipeExitDirection === 'up' ? 1 : superLikeOpacity,
              transform: `translateX(-50%) scale(${0.85 + 0.25 * (swipeExitDirection === 'up' ? 1 : superLikeOpacity)})`
            }}
            className="absolute bottom-36 left-1/2 pointer-events-none z-30 transition-transform duration-75"
          >
            <div className="stamp-badge stamp-superlike text-2xl sm:text-3xl font-black flex items-center gap-2">
              <Star className="w-6 h-6 fill-current" />
              <span>SUPER LIKE</span>
            </div>
          </div>

          {/* Card Info Overlay */}
          <div className="absolute bottom-4 left-4 right-4 z-20 pointer-events-none">
            <div className="flex items-end justify-between mb-2">
              <div className="flex-1 mr-2">
                <div className="flex items-center gap-2">
                  <h2 className="text-2xl sm:text-3xl font-black text-white tracking-tight drop-shadow-md">
                    {currentPet.name}
                  </h2>
                  <span className="text-2xl sm:text-3xl font-light text-white/90">
                    {currentPet.age}
                  </span>
                  {currentPet.verified && (
                    <div className="bg-blue-500 rounded-full p-0.5 shadow-md flex-shrink-0" title="Verified Good Boy/Girl">
                      <CheckCircle2 className="w-4 h-4 text-white" />
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-1.5 text-xs text-gray-200 mt-0.5 drop-shadow">
                  <MapPin className="w-3.5 h-3.5 text-[#fd267d] flex-shrink-0" />
                  <span className="truncate">{currentPet.distance} miles away • {currentPet.location}</span>
                </div>
              </div>

              {/* Info Button */}
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onOpenInfo(currentPet);
                }}
                className="w-10 h-10 rounded-full bg-white/20 backdrop-blur-md hover:bg-white/30 text-white flex items-center justify-center pointer-events-auto transition-transform hover:scale-110 active:scale-95 shadow-lg flex-shrink-0"
                title="View full profile"
              >
                <Info className="w-5 h-5" />
              </button>
            </div>

            {/* Species / Breed & Anthem Pill */}
            <div className="flex flex-wrap items-center gap-1.5 mb-2">
              <span className="px-2.5 py-0.5 rounded-full bg-white/20 backdrop-blur-md text-xs font-semibold text-white">
                {currentPet.species}: {currentPet.breed}
              </span>
              {currentPet.spotifyAnthem && (
                <span className="px-2.5 py-0.5 rounded-full bg-emerald-500/25 border border-emerald-500/40 backdrop-blur-md text-[11px] font-medium text-emerald-300 flex items-center gap-1">
                  <Music className="w-3 h-3" />
                  <span className="truncate max-w-[130px]">{currentPet.spotifyAnthem.title}</span>
                </span>
              )}
            </div>

            {/* Bio snippet */}
            <p className="text-xs sm:text-sm text-gray-200 line-clamp-2 leading-relaxed drop-shadow">
              {currentPet.bio}
            </p>

            {/* Passions chips preview */}
            {currentPet.passions?.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mt-2">
                {currentPet.passions.slice(0, 3).map((passion, i) => (
                  <span 
                    key={i}
                    className="px-2 py-0.5 rounded-full bg-black/40 border border-white/10 text-[11px] text-gray-300 backdrop-blur-sm"
                  >
                    {passion}
                  </span>
                ))}
                {currentPet.passions.length > 3 && (
                  <span className="px-2 py-0.5 rounded-full bg-black/40 border border-white/10 text-[11px] text-gray-400">
                    +{currentPet.passions.length - 3} more
                  </span>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Action Buttons Bar */}
      <div className="w-full max-w-sm flex items-center justify-between mt-4 sm:mt-5 px-3 z-20">
        {/* Rewind */}
        <button
          type="button"
          onClick={onRewind}
          disabled={!canRewind}
          className={`w-11 h-11 rounded-full flex items-center justify-center transition-all shadow-md cursor-pointer ${
            canRewind
              ? 'bg-[#1a1f29] hover:bg-[#252c3a] text-amber-400 border border-amber-400/30 hover:scale-110 active:scale-95 shadow-amber-500/10'
              : 'bg-white/5 text-gray-600 border border-white/5 cursor-not-allowed opacity-50'
          }`}
          title="Rewind (Z)"
        >
          <RotateCcw className="w-5 h-5" />
        </button>

        {/* Nope (Pass) */}
        <button
          type="button"
          onClick={() => triggerSwipe('left')}
          className="w-14 h-14 rounded-full bg-[#1a1f29] hover:bg-red-500/20 text-red-500 border border-red-500/30 flex items-center justify-center transition-all shadow-lg shadow-red-500/10 hover:scale-110 active:scale-90 cursor-pointer"
          title="Pass (Left Arrow)"
        >
          <X className="w-7 h-7 stroke-[2.5]" />
        </button>

        {/* Super Like */}
        <button
          type="button"
          onClick={() => triggerSwipe('up')}
          className="w-11 h-11 rounded-full bg-[#1a1f29] hover:bg-sky-500/20 text-sky-400 border border-sky-400/30 flex items-center justify-center transition-all shadow-md shadow-sky-500/10 hover:scale-110 active:scale-90 cursor-pointer"
          title="Super Like (Up Arrow / Enter)"
        >
          <Star className="w-5 h-5 fill-current" />
        </button>

        {/* Like */}
        <button
          type="button"
          onClick={() => triggerSwipe('right')}
          className="w-14 h-14 rounded-full bg-[#1a1f29] hover:bg-green-500/20 text-green-400 border border-green-400/30 flex items-center justify-center transition-all shadow-lg shadow-green-500/10 hover:scale-110 active:scale-90 cursor-pointer"
          title="Like (Right Arrow)"
        >
          <Heart className="w-7 h-7 fill-current" />
        </button>

        {/* Boost */}
        <button
          type="button"
          onClick={onActivateBoost}
          className={`w-11 h-11 rounded-full flex items-center justify-center transition-all shadow-md cursor-pointer ${
            boostActive
              ? 'bg-purple-600 text-white animate-pulse shadow-purple-500/50'
              : 'bg-[#1a1f29] hover:bg-purple-500/20 text-purple-400 border border-purple-400/30 hover:scale-110 active:scale-95 shadow-purple-500/10'
          }`}
          title="Boost Profile"
        >
          <Zap className="w-5 h-5 fill-current" />
        </button>
      </div>

      {/* Keyboard hints */}
      <div className="hidden sm:flex items-center gap-3 text-[11px] text-gray-500 mt-3 font-mono">
        <span className="bg-white/5 px-2 py-0.5 rounded border border-white/5">← Nope</span>
        <span className="bg-white/5 px-2 py-0.5 rounded border border-white/5">Space: Photo</span>
        <span className="bg-white/5 px-2 py-0.5 rounded border border-white/5">↑ Super Like</span>
        <span className="bg-white/5 px-2 py-0.5 rounded border border-white/5">→ Like</span>
      </div>
    </div>
  );
}
