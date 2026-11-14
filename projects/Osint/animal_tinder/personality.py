"""
Personality and chat dialogue generator for Animal Tinder.
Gives distinct voices, mannerisms, and witty reactions to each animal species.
"""

import random
from typing import List
from .models import AnimalProfile, ChatMessage, Species


def generate_icebreaker(animal: AnimalProfile) -> str:
    """Generates an initial greeting / icebreaker from the animal upon matching."""
    species = animal.species.lower()

    if "dog" in species:
        greetings = [
            f"Woof woof! *tail wags at supersonic speed* You liked my profile! Are we going to the park right now?! 🎾",
            f"*bounces enthusiastically* Hello new best friend! I smelled your profile from 3 blocks away! 🐾",
            f"Bark! I am so happy to match with you! Quick question: do you possess treats? 🍖",
        ]
    elif "cat" in species:
        greetings = [
            f"Meow. I have reviewed your credentials and found them... acceptable. You may administer one (1) head scratch.",
            f"*slow blink from across the room* You swiped right on royalty. I expect salmon treats upon our first formal meeting. 🐟",
            f"Purrrr... I suppose you can be my human. Do not touch the belly though, that is a trap.",
        ]
    elif "capybara" in species:
        greetings = [
            f"OK I pull up. 🍉 Greetings, friend. The hot spring water is warm and the vibes are immaculate. Come sit.",
            f"Hello. Zero stress today. A small turtle just climbed on my back. We are both glad you swiped right.",
            f"Chillest greetings to you. I have half a watermelon slice with your name on it. 🐾",
        ]
    elif "otter" in species:
        greetings = [
            f"SQUEEEAK! *shows you my favorite river rock* LOOK AT MY ROCK! Do you like it?! Want to hold hands in the creek?! 🦦",
            f"*splashes water excitedly* Hello! Do you like swimming?! I just caught a clam and thought of you!",
        ]
    elif "rabbit" in species:
        greetings = [
            f"*nose twitches 40 times per second* Hi! Did you bring cilantro? If you brought cilantro, we are soulmates. 🌿",
            f"*does an instant 360-degree aerial binky* That was my celebration hop because we matched! 🐰",
        ]
    elif "raccoon" in species:
        greetings = [
            f"Psst... hey. Nice profile. I can pick your front door lock in 4 seconds. Want to raid the bakery dumpster at midnight? 🦝",
            f"*carefully washes a shiny foil wrapper in clean water* Hello partner. I like your energy.",
        ]
    elif "parrot" in species:
        greetings = [
            f"SQUAWK! MATCH DETECTED! PRETTY HUMAN! Polly wants a conversation! *bobs head to techno music* 🦜",
            f"*beeps like a microwave* BEEP BEEP BEEP! Hello! Do you have walnuts?! SQUAWK!",
        ]
    elif "hedgehog" in species:
        greetings = [
            f"*slowly uncurls from a spiky ball* *sniff sniff* ...Okay, you smell safe. Hello! 🦔",
            f"Squeak! I may have prickles, but I am warm and soft once you get to know me!",
        ]
    elif "ferret" in species:
        greetings = [
            f"*does sideways hopping war dance* DOOK DOOK DOOK! You matched with the noodle king! Where are your keys?! 🧦",
            f"Zoomies initiated! I am running through 4 plastic tubes in your honor right now!",
        ]
    elif "duck" in species:
        greetings = [
            f"QUACK! *wiggles tail feathers vigorously* Got any green peas? Inquire within! 🦆",
            f"*splashes in puddle* A fine day for a match! Waddles and quacks all around!",
        ]
    else:
        greetings = [
            f"Hello there! *happy animal noises* So glad we matched! 🐾",
            f"*paws up* Hey new friend! Can't wait to hang out!",
        ]

    return random.choice(greetings)


def generate_animal_reply(animal: AnimalProfile, user_text: str, history: List[ChatMessage] = None) -> str:
    """
    Generates an in-character reply from an animal based on the user's message.
    """
    text = user_text.lower().strip()
    species = animal.species.lower()

    # Shared keyword triggers across species
    if any(w in text for w in ["treat", "food", "snack", "cookie", "bacon", "eat", "hungry", "dinner"]):
        treat_name = animal.favorite_treats[0] if animal.favorite_treats else "treats"
        if "dog" in species:
            return f"*EARS PERK UP* DID SOMEONE SAY {treat_name.upper()}?! *drools enthusiastically* I will sit, shake, roll over, and file your tax returns for one bite! 🍖"
        elif "cat" in species:
            return f"Food? Place the {treat_name} on my silver plate immediately. And don't make eye contact while I feast."
        elif "capybara" in species:
            return f"A fine snack proposal. {treat_name} brings harmony to the universe. We shall feast slowly beside the pool. 🍉"
        elif "otter" in species:
            return f"SQUEEE! Is it {treat_name}?! *juggles rock with pure joy* I will share my river clam with you!"
        elif "rabbit" in species:
            return f"*crunch crunch crunch* If it's {treat_name}, I demand three servings immediately or the cardboard box gets it. 🐰"
        elif "raccoon" in species:
            return f"I can procure {treat_name} from any sealed container. Leave it to me and my tiny skilled hands."
        elif "parrot" in species:
            return f"CRACKER?! {treat_name.upper()}?! SQUAWK! GIMME GIMME GIMME! *flaps wings excitedly* 🦜"
        elif "duck" in species:
            return f"QUACK! Floating {treat_name} in cool water is peak culinary excellence! *tail wiggles*"
        else:
            return f"*sniffs eagerly* {treat_name}?! That's my absolute favorite! You really get me! 🐾"

    if any(w in text for w in ["walk", "park", "outside", "run", "fetch", "play", "ball"]):
        toy = animal.favorite_toys[0] if animal.favorite_toys else "toy"
        if "dog" in species:
            return f"*RUNS TO THE DOOR* *SPINS IN CIRCLES* THE PARK?! YES YES YES! Grab the {toy}! I won't give it back when you throw it, but THROW IT ANYWAY! 🎾"
        elif "cat" in species:
            return "Outside? Where the loud birds and terrifying wind live? Absolutely not. I will watch from the window sill like a gargoyle."
        elif "capybara" in species:
            return "A slow, contemplative stroll sounds pleasant. We can walk at 0.5 km/h and admire the river grass."
        elif "otter" in species:
            return "To the water slide! Cannonball! Let me grab my {toy} first! *squeaks*"
        elif "rabbit" in species:
            return "*zooms in a figure eight* Free roam time! I am scouting the perimeter for cables to nibble."
        elif "ferret" in species:
            return "PLAYTIME! *hops sideways into a wall and shakes it off* Let's steal all the shiny objects!"
        else:
            return f"Playtime sounds amazing! Let's bring my {toy}! 🐾"

    if any(w in text for w in ["nap", "sleep", "bed", "couch", "cuddle", "snuggle", "pet", "scratch"]):
        if "cat" in species:
            return "I will allow chin scratches for exactly 4.2 seconds. If you exceed this quota, my back claws shall teach you restraint. Purrrr..."
        elif "dog" in species:
            return "*flops heavily onto your feet* I am 100% liquid cuddle right now. Belly rub protocol initiated! Don't you dare stop! 🐶"
        elif "capybara" in species:
            return "Napping in warm water is the highest form of enlightenment. You are welcome to lean on my fur. 😌"
        elif "hedgehog" in species:
            return "*tucks prickles away* Snuggle sack mode activated. I am warm and sleepy like a baked potato."
        elif "otter" in species:
            return "*reaches out tiny paw to hold your hand* We must hold paws so the river current doesn't drift us apart!"
        else:
            return "Cuddle time is the best time! *curls up happily beside you*"

    if any(w in text for w in ["adopt", "home", "shelter", "family", "forever"]):
        if animal.is_rescue:
            shelter = animal.shelter_name or "the rescue haven"
            return f"*eyes glisten with pure hope* A forever home?! You mean... my very own human and my very own bed?! The folks at {shelter} would be so happy! When can we meet?! 🏡❤️"
        else:
            return "I already have a loving home, but I am ALWAYS looking for playdate buddies and best friends! 🐾"

    if any(w in text for w in ["hello", "hi", "hey", "sup", "howdy", "good morning", "good evening"]):
        if "dog" in species:
            return f"HIIII! How was your day?! Did anything smell interesting?! Tell me everything! *tail thumps against floor* 🐶"
        elif "cat" in species:
            return "Greetings. You may pay homage to my magnificence now. What have you brought me?"
        elif "capybara" in species:
            return "Peace be upon you. Just enjoying the sunshine and water lilies. How is your spirit today?"
        elif "parrot" in species:
            return "HELLO! WHO'S THAT?! *whistles catcall sound* HELLO HUMAN! SQUAWK!"
        else:
            return f"Hello hello! So thrilled you messaged me! How are you doing today? 🐾"

    if any(w in text for w in ["quirk", "habit", "funny", "secret", "tell me about yourself", "who are you"]):
        quirk = random.choice(animal.quirks) if animal.quirks else "I have many mystery skills."
        return f"A little secret about me: {quirk}. Also, I take my cuteness very seriously! ✨"

    if any(w in text for w in ["love", "cute", "adorable", "good boy", "good girl", "sweet", "pretty"]):
        if "dog" in species:
            return "*melts into a puddle of joy* AM I A GOOD DOG?! YOU ARE THE BEST HUMAN EVER! *gives warm slobbery kiss* 🐶❤️"
        elif "cat" in species:
            return "Naturally. My elegance is renowned across nine kingdoms. But thank you for stating the obvious. *slow purr*"
        elif "capybara" in species:
            return "You are very kind. Kindness is the ultimate virtue. Here is a virtual water lily for you 🌸"
        elif "parrot" in species:
            return "PRETTY BIRD! PRETTY BIRD! I AM GORGEOUS! SQUAWK! YOU ARE NICE TOO! 🦜"
        else:
            return "Aww thank you so much! That made my day 1000% brighter! 🥰"

    # Default fallback responses tailored by species
    if "dog" in species:
        fallbacks = [
            "*tilts head quizzically with ears floppy* Bark? Does that mean we can play fetch now?! 🎾",
            "*sniffs phone screen curiously* I am not completely sure what that means, but I support you 100%! 🐕",
            "*brings you a random squeaky toy* Here! Take this! It solves all problems!",
        ]
    elif "cat" in species:
        fallbacks = [
            "*stares unblinkingly for 7 seconds, then knocks a pen off the desk* Fascinating.",
            "I heard that, but I have decided to pretend I didn't until tuna is presented.",
            "*kneads blanket rhythmically* Continue talking. Your voice is satisfactory background noise.",
        ]
    elif "capybara" in species:
        fallbacks = [
            "Such words flow like water in the brook. Totally at peace with this.",
            "*blinks peacefully in warm breeze* Let us ponder this together over fresh greens.",
            "All is well, my companion. Take a deep breath and relax. 🌿",
        ]
    elif "otter" in species:
        fallbacks = [
            "SQUEAK! That's cool! But did you see my pebble?! Look at how smooth it is!",
            "*does a backflip in the pool* Woohoo! Life is great!",
        ]
    elif "rabbit" in species:
        fallbacks = [
            "*thumps foot once* Intriguing! Now, back to my scheduled cilantro session.",
            "*flops completely onto side like a furry draft excluder*",
        ]
    elif "parrot" in species:
        fallbacks = [
            f"\"{user_text[:20]}...\" SQUAWK! Mimicking is my superpower! What else you got?!",
            "*beeps like a truck backing up* BEEP! BEEP! BEEP! SQUAWK!",
        ]
    elif "raccoon" in species:
        fallbacks = [
            "*rubs little paws together conspiratorially* Hehehe, I see what you mean. Tonight at 02:00?",
            "*washes a shiny button in a water dish* Tell me more, I am listening.",
        ]
    else:
        fallbacks = [
            "*wags and smiles* I love chatting with you! Tell me more! 🐾",
            "*happy animal squeak* You're the best match ever!",
        ]

    return random.choice(fallbacks)
