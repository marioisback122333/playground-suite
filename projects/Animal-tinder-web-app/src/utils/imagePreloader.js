// Utility to preload pet photos in memory so swiping is instantaneous with zero flicker
const loadedCache = new Set();

export function preloadPetImages(pets = []) {
  if (typeof window === 'undefined') return;

  pets.filter(Boolean).forEach((pet) => {
    if (Array.isArray(pet.photos)) {
      pet.photos.forEach((url) => {
        if (url && !loadedCache.has(url)) {
          const img = new Image();
          img.src = url;
          loadedCache.add(url);
        }
      });
    }
  });
}
