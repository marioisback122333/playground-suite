export const INITIAL_USER_PROFILE = {
  name: "Barnaby",
  species: "Dog",
  breed: "Golden Retriever / Fluffball",
  age: 3,
  location: "Central Bark, NY",
  bio: "Professional stick evaluator 🪵, Olympic zoomie champion 🥇. I will sniff your butt on the first date and I will not apologize. Looking for someone who drops food on the kitchen floor.",
  photos: [
    "https://images.unsplash.com/photo-1552053831-71594a27632d?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1537151625747-768eb6cf92b2?auto=format&fit=crop&w=800&q=80",
    "https://images.unsplash.com/photo-1583511655857-d19b40a7a54e?auto=format&fit=crop&w=800&q=80"
  ],
  passions: ["Stick Collecting", "Belly Rubs", "Bacon", "Zoomies", "Tennis Balls", "Mud Puddles"],
  lifestyle: {
    diet: "Gourmet Kibble + Whatever human drops",
    activityLevel: "Hyperactive zoomies, then deep coma",
    livingSituation: "Sleeps horizontally across human's bed",
    socialStyle: "Loves literally everyone and their grandma"
  },
  spotifyAnthem: {
    title: "Who Let The Dogs Out",
    artist: "Baha Men"
  },
  promptAnswers: [
    { question: "I'm convinced that...", answer: "The vacuum cleaner is an interdimensional predator sent to destroy my lineage." },
    { question: "My most irrational fear...", answer: "The bath tub faucet turning on." },
    { question: "Together we could...", answer: "Pretend we haven't been fed yet when the other human comes home." }
  ]
};

export const ANIMAL_PROFILES = [
  {
    id: "pet_1",
    name: "Luna",
    species: "Cat",
    breed: "British Shorthair / Void Queen",
    age: 2,
    distance: 2,
    location: "Sunny Kitchen Counter",
    verified: true,
    superLikedByMe: false,
    photos: [
      "https://images.unsplash.com/photo-1514888286974-6c03e2ca1dba?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1573865526739-10659fec78a5?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1543852786-1cf6624b9987?auto=format&fit=crop&w=800&q=80"
    ],
    bio: "60% fluff, 40% murderous rage. Swipe right if you're willing to be stared at while you sleep. Don't touch my belly unless you want stitches. 😾💅",
    passions: ["Laser Dot Chaser", "3AM Sprints", "Knocking Cups Off Tables", "Cardboard Boxes", "Catnip"],
    lifestyle: {
      diet: "Tuna fillet & the souls of mice",
      activityLevel: "Sleeps 19 hrs, then parkour at 3:14 AM",
      livingSituation: "High-rise sunbeam monopoly",
      socialStyle: "Aloof until hungry"
    },
    spotifyAnthem: {
      title: "Look What You Made Me Do",
      artist: "Taylor Swift"
    },
    promptAnswers: [
      { question: "A typical Sunday looks like...", answer: "Sitting on human's laptop precisely when they have an urgent Zoom meeting." },
      { question: "I want someone who...", answer: "Knows that 2 belly rubs is heaven, but the 3rd rub triggers immediate combat." }
    ],
    autoMatchProbability: 0.9,
    initialMessage: "I see you have good taste. What's your stance on 3 AM sprinting sessions?",
    replies: [
      "Purrr. That's acceptable. Are you bringing treats or just excuses? 🐟",
      "I might let you share my sunny spot on the carpet. Might. Don't get cocky.",
      "Just knocked over a glass of water to celebrate our match! 😼✨",
      "Meet me at the window sill tonight. Bring the premium catnip."
    ]
  },
  {
    id: "pet_2",
    name: "Milo",
    species: "Dog",
    breed: "Corgi / Loaf of Bread",
    age: 4,
    distance: 1,
    location: "Dog Park Bench #4",
    verified: true,
    superLikedByMe: false,
    photos: [
      "https://images.unsplash.com/photo-1546527868-ccb7ee7dfa6a?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1589941013453-ec89f33b5e95?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1612774412771-005f127a4154?auto=format&fit=crop&w=800&q=80"
    ],
    bio: "Short legs, giant heart, aerodynamic booty. I waddle, I conquer, I herd everything in sight including your vacuum cleaner. 🍞✨",
    passions: ["Herding Humans", "Butt Wiggles", "Pup Cups", "Barking at Leaves", "Sunbathing"],
    lifestyle: {
      diet: "Pup-cups from Starbucks and cheddar cheese",
      activityLevel: "Low ground clearance, high torque",
      livingSituation: "Fenced yard paradise",
      socialStyle: "Befriends squirrels unsuccessfully"
    },
    spotifyAnthem: {
      title: "Low (Apple Bottom Jeans)",
      artist: "Flo Rida"
    },
    promptAnswers: [
      { question: "I'm convinced that...", answer: "Short legs make me closer to the food dropped on the floor. It's pure physics." },
      { question: "Best travel story...", answer: "Got stuck under the couch trying to fetch a tennis ball, had to be rescued with peanut butter." }
    ],
    autoMatchProbability: 0.95,
    initialMessage: "Hey!! Did someone say park date?! I can do 15 butt wiggles per second! 🐶💨",
    replies: [
      "WOOF! You look like someone who knows where the best grass smells are!",
      "I'm currently doing the sploot on the cool tiles, thinking about us. 🐾",
      "Wanna split a puppuccino this weekend? My treat (human's card). ☕",
      "10/10 would bark at mailman with you!"
    ]
  },
  {
    id: "pet_3",
    name: "Sir Reginald",
    species: "Bunny",
    breed: "Holland Lop / Duke of Carrots",
    age: 1,
    distance: 3,
    location: "The Vegetable Crisper Drawer",
    verified: true,
    superLikedByMe: false,
    photos: [
      "https://images.unsplash.com/photo-1585110396000-c9ffd4e4b308?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1518796745738-41048802f99a?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1591382364683-b057a882929b?auto=format&fit=crop&w=800&q=80"
    ],
    bio: "Aristocrat by day, baseboard nibbler by night. Looking for someone to groom my ears and respect my emotional boundaries. 🥕👑",
    passions: ["Timothy Hay Sommelier", "Binkies", "Cord Chewing", "Ear Flops", "Kale"],
    lifestyle: {
      diet: "Organic kale, artisanal hay, spicy iPhone cables",
      activityLevel: "Statue mode until 10 PM, then supersonic binkies",
      livingSituation: "Custom wooden castle with hay penthouse",
      socialStyle: "Polite but judgmental"
    },
    spotifyAnthem: {
      title: "Jump",
      artist: "Van Halen"
    },
    promptAnswers: [
      { question: "Dating me is like...", answer: "Living with royalty that occasionally poops perfect little spheres." },
      { question: "A red flag I look out for...", answer: "People who don't offer the crunchy stem of the romaine lettuce first." }
    ],
    autoMatchProbability: 0.85,
    initialMessage: "A courteous thud of the hind paw to you! Shall we discuss artisanal clover varieties?",
    replies: [
      "Splendid! I just performed a triple binky in mid-air upon seeing your message. 🐇",
      "I have hidden 4 pieces of cilantro behind the armchair. It is our emergency reserve.",
      "My human tried to put a little top hat on me today. I tolerated it for precisely 12 seconds.",
      "Let us frolic in the living room once the noisy monster (roomba) is asleep!"
    ]
  },
  {
    id: "pet_4",
    name: "Oswald",
    species: "Raccoon",
    breed: "Trash Panda / Snack Heist Specialist",
    age: 3,
    distance: 4,
    location: "Behind the Denny's Dumpster",
    verified: false,
    superLikedByMe: false,
    photos: [
      "https://images.unsplash.com/photo-1590422749897-476722a36b32?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1589656966895-2f33e7653819?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1584852923955-46540c476785?auto=format&fit=crop&w=800&q=80"
    ],
    bio: "I got opposable thumbs, great night vision, and no shame. Let's wash grapes in a puddle together. Warning: I will steal your shiny keys. 🦝🍕",
    passions: ["Dumpster Diving", "Midnight Shenanigans", "Shiny Objects", "Finger Dexterity", "Pizza Crusts"],
    lifestyle: {
      diet: "Anything edible, especially pizza crusts & half donuts",
      activityLevel: "Night owl mastermind",
      livingSituation: "Hollow oak tree & attic duplex",
      socialStyle: "Gang leader of local trash bandits"
    },
    spotifyAnthem: {
      title: "Smooth Criminal",
      artist: "Michael Jackson"
    },
    promptAnswers: [
      { question: "The key to my heart is...", answer: "Leaving the recycling bin lid unlocked on Thursday nights." },
      { question: "My secret talent is...", answer: "Unscrewing peanut butter jars in complete pitch darkness in 4.2 seconds." }
    ],
    autoMatchProbability: 0.88,
    initialMessage: "Psst... you look like someone who appreciates a freshly sourced french fry. Need a heist partner?",
    replies: [
      "Hehe! I just found half a pepperoni pizza behind the Italian joint. Dinner is served! 🍕",
      "Look at my hands. Look at these little grabby fingers. I'm stealing your heart already.",
      "Meet me on the roof at midnight. Wear dark colors.",
      "Human locked the bin today. Amateur move. I already found the bolt cutter."
    ]
  },
  {
    id: "pet_5",
    name: "Gidget",
    species: "Capybara",
    breed: "Chill Master / Friend of All",
    age: 5,
    distance: 7,
    location: "Thermal Hot Spring",
    verified: true,
    superLikedByMe: false,
    photos: [
      "https://images.unsplash.com/photo-1598755257130-c2aaca1f061c?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1563281577-a7be47e20db9?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1534447677768-be436bb09401?auto=format&fit=crop&w=800&q=80"
    ],
    bio: "Zero drama. 100% Zen. Currently sitting in a warm bath with a yuzu fruit balanced on my head. Crocodiles, birds, and ducks all chill with me. 🧘🍊",
    passions: ["Hot Springs", "Being Rode By Birds", "Napping", "Munching Grass", "Extreme Relaxation"],
    lifestyle: {
      diet: "Fresh river reeds and seasonal melons",
      activityLevel: "Resting heart rate: 12 bpm",
      livingSituation: "Tropical lagoon paradise",
      socialStyle: "Universally beloved by all kingdoms of life"
    },
    spotifyAnthem: {
      title: "Don't Worry Be Happy",
      artist: "Bobby McFerrin"
    },
    promptAnswers: [
      { question: "I won't shut up about...", answer: "How unnecessary stress is when there is a warm puddle available." },
      { question: "My ideal first date...", answer: "Floating side-by-side in warm water without speaking for 4 hours." }
    ],
    autoMatchProbability: 0.98,
    initialMessage: "Ok I pull up. 🍊 How is your vibrational frequency today, my furry friend?",
    replies: [
      "Peace and harmony to you. Feel free to rest on my back whenever you need comfort.",
      "Life is good. The water temperature is 38°C and there is an abundance of grass.",
      "Birds are resting on my forehead as we speak. I send their blessings to you.",
      "Take a deep breath. Exhale the zoomies. Inhale the tranquility. 🌿"
    ]
  },
  {
    id: "pet_6",
    name: "Zeus",
    species: "Dog",
    breed: "Siberian Husky / Opera Singer",
    age: 3,
    distance: 5,
    location: "Living Room Floor (Dramatic)",
    verified: true,
    superLikedByMe: false,
    photos: [
      "https://images.unsplash.com/photo-1568572933382-74d440642117?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1605568427561-40dd23c2acea?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1590419690008-905895e8fe0d?auto=format&fit=crop&w=800&q=80"
    ],
    bio: "Grammy-nominated vocalist 🎤. I scream when I'm happy, I scream when I'm sad, I scream when the dinner is 0.003 seconds late. Snow enthusiast. ❄️🐺",
    passions: ["Dramatic Howling", "Digging Couches", "Running 50 Miles", "Ignoring Commands", "Snow"],
    lifestyle: {
      diet: "Raw steaks and ice cubes (crunch crunch)",
      activityLevel: "Extreme marathoner & dramatic thespian",
      livingSituation: "Air-conditioned snow fort",
      socialStyle: "Will debate you loudly about dinner time"
    },
    spotifyAnthem: {
      title: "Bohemian Rhapsody",
      artist: "Queen"
    },
    promptAnswers: [
      { question: "I'm looking for someone who...", answer: "Will harmonize with me during the noon siren." },
      { question: "Two truths and a lie...", answer: "I love snow. I love screaming. I am a very calm listener." }
    ],
    autoMatchProbability: 0.9,
    initialMessage: "AWOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOO! 🐺🎶 (That means hi)",
    replies: [
      "AWOOOOOOOOOOOOOOOOO! Did you hear my voice note?! That was pitch perfect high C!",
      "My human said 'Zeus be quiet' so naturally I howled for another 45 minutes.",
      "Let's go sprint across a snowfield until our paws freeze!",
      "You have such symmetrical ears. Would love to scream in them sometime."
    ]
  },
  {
    id: "pet_7",
    name: "Pip & Squeak",
    species: "Otter",
    breed: "Asian Small-Clawed Otter / Hand-Holder",
    age: 2,
    distance: 6,
    location: "River Bank Pebble Collection",
    verified: true,
    superLikedByMe: false,
    photos: [
      "https://images.unsplash.com/photo-1618172193763-c511deb635ca?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1582234372722-50d7ccc30ebd?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1589652717521-10c0d092dea9?auto=format&fit=crop&w=800&q=80"
    ],
    bio: "We sleep holding hands so we don't float away. I have a favorite rock that I keep in my skin pocket. I will show it to you if you are special. 🦦💎",
    passions: ["Holding Hands", "Pocket Rocks", "Water Slides", "Cracking Clams", "Squeaking"],
    lifestyle: {
      diet: "Fresh clams, river shrimp, and fish heads",
      activityLevel: "Underwater ballet and belly-sliding",
      livingSituation: "Freshwater stream condo",
      socialStyle: "Inseparable cuddle puddle"
    },
    spotifyAnthem: {
      title: "I Want to Hold Your Hand",
      artist: "The Beatles"
    },
    promptAnswers: [
      { question: "My most prized possession...", answer: "This smooth obsidian pebble I found in 2024. Fits right in my armpit pouch." },
      { question: "Together we could...", answer: "Hold hands while we drift down the gentle river current." }
    ],
    autoMatchProbability: 0.92,
    initialMessage: "Squeeeeak! 🦦 Look at this rock I found for you! *holds out shiny pebble*",
    replies: [
      "*juggles 3 pebbles on belly* That was just for you! Did you see my form?",
      "Let's go slip-and-sliding on the muddy embankment after the rain!",
      "I promise never to let go of your paw while we nap on the kelp bed. 💕",
      "Clam bake at 6 PM? You bring the appetite, I'll smash the shells!"
    ]
  },
  {
    id: "pet_8",
    name: "Professor Hoot",
    species: "Bird",
    breed: "Barn Owl / Night Philosopher",
    age: 6,
    distance: 8,
    location: "Hollow Oak Library",
    verified: true,
    superLikedByMe: false,
    photos: [
      "https://images.unsplash.com/photo-1579202673506-ca3ce28943ef?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1543549790-8b5f4a028cfb?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1516642499105-532e8bc1a437?auto=format&fit=crop&w=800&q=80"
    ],
    bio: "PhD in Mouse Aerodynamics. Can rotate my head 270 degrees to spot red flags in your bio. Seeking intelligent conversation and someone who doesn't panic in the dark. 🦉📚",
    passions: ["Silent Flight", "Late Night Trivia", "Head Swivels", "Staring Contests", "Ancient Woods"],
    lifestyle: {
      diet: "Free-range field mice and quiet contemplation",
      activityLevel: "Silent swooper under moonlight",
      livingSituation: "Historic bell tower penthouse",
      socialStyle: "Mysterious observer"
    },
    spotifyAnthem: {
      title: "Sound of Silence",
      artist: "Simon & Garfunkel"
    },
    promptAnswers: [
      { question: "A fun fact I love...", answer: "My flight feathers make zero decibels of sound. I am nature's stealth bomber." },
      { question: "You should NOT message me if...", answer: "You think daylight is superior to the poetic glow of the harvest moon." }
    ],
    autoMatchProbability: 0.85,
    initialMessage: "Hoo goes there? A fine creature indeed. What ponderings occupy your nocturnal mind?",
    replies: [
      "Intriguing response. My pupils dilated by approximately 300% upon reading that.",
      "I am observing the stars tonight. One of them resembles a particularly juicy vole.",
      "Can your neck rotate 270 degrees? No matter, your front-facing gaze is mesmerizing enough.",
      "Meet me at the belfry when the town clock strikes twelve."
    ]
  },
  {
    id: "pet_9",
    name: "Rusty",
    species: "Fox",
    breed: "Red Fox / Cunning Charmer",
    age: 2,
    distance: 3,
    location: "Autumn Leaf Pile",
    verified: true,
    superLikedByMe: false,
    photos: [
      "https://images.unsplash.com/photo-1516934024742-b461fba47600?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1474511320723-9a56873ee008?auto=format&fit=crop&w=800&q=80",
      "https://images.unsplash.com/photo-1534188753412-3e26d0d618d6?auto=format&fit=crop&w=800&q=80"
    ],
    bio: "Cat software running on dog hardware with dolphin audio drivers. 🦊 Gorgeous coat, bushy tail, and an unhealthy obsession with stealing socks.",
    passions: ["Sock Thefts", "Leaf Pouncing", "Geeky Giggles", "Snow Diving", "Forest Treks"],
    lifestyle: {
      diet: "Wild blackberries and stolen chicken nuggets",
      activityLevel: "High agility parkour and trampoline jumping",
      livingSituation: "Enchanted birch grove",
      socialStyle: "Playful trickster"
    },
    spotifyAnthem: {
      title: "What Does the Fox Say?",
      artist: "Ylvis"
    },
    promptAnswers: [
      { question: "I'm convinced that...", answer: "All white ankle socks are actually small rabbits that must be relocated under the porch." },
      { question: "My favorite sound...", answer: "The crisp crunch of dry autumn leaves beneath my paws." }
    ],
    autoMatchProbability: 0.9,
    initialMessage: "Hehehe ring-ding-ding! 🦊 Is that a fresh sock in your mouth or are you just happy to see me?",
    replies: [
      "*giggles and does a 360 spin* You're quick! I like someone with fast reflexes.",
      "I know where the human keeps the bacon snacks. Team up with me?",
      "Bet I can jump 4 feet straight into the air and land in a leaf pile. Watch this!",
      "You've got that wild glint in your eyes. Let's go explore the forbidden yard."
    ]
  }
];

export const EXPLORE_CATEGORIES = [
  { id: "all", name: "All Creatures", icon: "🐾", desc: "Discover every lovely creature nearby" },
  { id: "dogs", name: "Goodest Boys & Girls", species: "Dog", icon: "🐕", desc: "Tail waggers, zoomies & stick connoisseurs" },
  { id: "cats", name: "Royal Felines", species: "Cat", icon: "🐈", desc: "Sassy sunbeam monopolizers & box sitters" },
  { id: "bunnies", name: "Hop Masters", species: "Bunny", icon: "🐇", desc: "Ear-floppers and artisanal hay critics" },
  { id: "exotics", name: "Wild & Exotic", species: "other", icon: "🦝", desc: "Trash pandas, capybaras, otters & owls" },
  { id: "verified", name: "Verified Good Pets", verifiedOnly: true, icon: "💎", desc: "Officially certified 100% good animals" }
];
