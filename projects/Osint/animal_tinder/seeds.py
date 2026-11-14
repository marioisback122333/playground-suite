"""
Curated seed profiles for Animal Tinder.
Packed with personality, witty bios, ASCII art avatars, and badges.
"""

from typing import List
from .models import AnimalProfile, LookingFor, Species


def get_default_profiles() -> List[AnimalProfile]:
    return [
        AnimalProfile(
            id="pet_dog_luna",
            name="Luna",
            species=Species.DOG.value,
            breed="Golden Retriever",
            age=2.0,
            gender="Female",
            bio="Certified good girl. Professional tennis ball collector (never returning it, only throw). Loves belly rubs, muddy puddles, and sprinting full speed at 3 AM.",
            location="Sunnyvale Dog Park",
            distance_km=1.2,
            energy_level=5,
            cuddle_factor=5,
            treat_motivation=5,
            vocal_score=2,
            quirks=[
                "Tilts head 45 degrees whenever you say 'walk'",
                "Believes the vacuum cleaner is a demon",
                "Snorts when excited",
            ],
            favorite_toys=["Fuzzy squeaky duck", "Kong with peanut butter", "Stolen sock"],
            favorite_treats=["Chicken jerky", "Peanut butter", "Ice cubes"],
            badges=["Zoomies Master", "Good With Kids", "Velcro Dog", "Vaccinated"],
            is_rescue=False,
            looking_for=LookingFor.PLAYDATE.value,
            avatar_ascii="""
   / \\__
  (    @\\___
  /         O
 /   (_____/
/_____/   U
            """.strip(),
            image_url="https://images.unsplash.com/photo-1552053831-71594a27632d?w=600&auto=format&fit=crop&q=80",
            match_probability=0.88,
        ),
        AnimalProfile(
            id="pet_cat_reginald",
            name="Sir Reginald III",
            species=Species.CAT.value,
            breed="British Shorthair",
            age=4.0,
            gender="Male",
            bio="Aristocratic feline. I demand wet food at precisely 06:00 and 18:00. Looking for a human servant who understands the boundary between 2 belly pets (acceptable) and 3 belly pets (treason).",
            location="Nob Hill, San Francisco",
            distance_km=3.8,
            energy_level=2,
            cuddle_factor=3,
            treat_motivation=4,
            vocal_score=3,
            quirks=[
                "Knocks water glasses off tables to test gravity",
                "Sits inside cardboard boxes half his size",
                "Stares intensely at blank corners of the wall",
            ],
            favorite_toys=["Laser pointer dot (elusive nemesis)", "Plastic bottle cap", "Expensive velvet pillow"],
            favorite_treats=["Freeze-dried salmon", "Cat grass", "Temptations chicken bites"],
            badges=["Royal Lineage", "Box Enthusiast", "Sunbeam Connoisseur", "Microchipped"],
            is_rescue=False,
            looking_for=LookingFor.NAP_BUDDY.value,
            avatar_ascii="""
 /\\_/\\
( o.o )
 > ^ <
            """.strip(),
            image_url="https://images.unsplash.com/photo-1514888286974-6c03e2ca1dba?w=600&auto=format&fit=crop&q=80",
            match_probability=0.72,
        ),
        AnimalProfile(
            id="pet_capy_barnaby",
            name="Barnaby",
            species=Species.CAPYBARA.value,
            breed="Greater Capybara",
            age=3.5,
            gender="Male",
            bio="OK I pull up. The chillest creature on Earth. Birds frequently perch on my head and that is totally fine. Seeking a partner for soaking in warm pools and munching on watermelon slices.",
            location="Botanical Wetland Preserve",
            distance_km=7.5,
            energy_level=1,
            cuddle_factor=5,
            treat_motivation=4,
            vocal_score=1,
            quirks=[
                "Zero stress detected in entire existence",
                "Can hold a melon on snout for 20 minutes",
                "Lets turtles ride his back",
            ],
            favorite_toys=["Floating wooden log", "Natural hot tub", "Ducks"],
            favorite_treats=["Crispy watermelon", "Sweet potato", "Fresh hay"],
            badges=["Zen Master", "Universal Friend", "Zero Drama", "Spa Connoisseur"],
            is_rescue=False,
            looking_for=LookingFor.BESTIES.value if hasattr(LookingFor, "BESTIES") else "Besties / Chill Vibes",
            avatar_ascii="""
 (\\_/)
 ( •_•)
 / >🍉
            """.strip(),
            image_url="https://images.unsplash.com/photo-1588167056547-b53fa65fa448?w=600&auto=format&fit=crop&q=80",
            match_probability=0.95,
        ),
        AnimalProfile(
            id="pet_otter_pip",
            name="Pip",
            species=Species.OTTER.value,
            breed="Asian Small-Clawed Otter",
            age=1.5,
            gender="Male",
            bio="Squeaky water puppy! I have a special pocket where I keep my favorite rock. If I like you, I will show you my rock, but you can only look with your eyes, not paws.",
            location="Harbor Creek Aquarium",
            distance_km=5.0,
            energy_level=5,
            cuddle_factor=4,
            treat_motivation=5,
            vocal_score=5,
            quirks=[
                "Holds hands while sleeping so we don't float away",
                "Juggles smooth river stones like a circus performer",
                "Squeaks at 80 decibels when shrimp arrives",
            ],
            favorite_toys=["My Favorite Smooth Rock", "Squeaky plastic fish", "Water slide"],
            favorite_treats=["Jumbo shrimp", "Fresh river clams", "Crushed ice pellets"],
            badges=["Hand Holder", "Stone Juggler", "High Voltage", "Splish Splash"],
            is_rescue=True,
            shelter_name="Coastal Marine Wildlife Rescue",
            looking_for=LookingFor.PLAYDATE.value,
            avatar_ascii="""
  (o_o)
 ~(  o )~
   `\"\"`
            """.strip(),
            image_url="https://images.unsplash.com/photo-1563281577-a7be47e20db9?w=600&auto=format&fit=crop&q=80",
            match_probability=0.85,
        ),
        AnimalProfile(
            id="pet_dog_buster",
            name="Buster",
            species=Species.DOG.value,
            breed="Pitbull & Lab Mix (Rescue)",
            age=3.0,
            gender="Male",
            bio="Big blockhead, bigger heart. 65 lbs of pure cuddles who thinks he is a 5 lb lapdog. Survived the streets, now looking for my forever human and couch to snore on.",
            location="Downtown Humane Haven",
            distance_km=2.4,
            energy_level=3,
            cuddle_factor=5,
            treat_motivation=5,
            vocal_score=1,
            quirks=[
                "Sits on your foot to make sure you can never abandon him",
                "Snores like a chainsaw with a broken carburetor",
                "Wears cute pajamas when it's chilly",
            ],
            favorite_toys=["Unchewable black Kong", "Rope tug-of-war", "Fleece blanket"],
            favorite_treats=["String cheese", "Beef liver bites", "Carrot sticks"],
            badges=["Adoptable Now", "Cuddle Champion", "Gentle Giant", "Vaccinated", "Neutered"],
            is_rescue=True,
            shelter_name="Second Chance Animal Shelter",
            looking_for=LookingFor.FOREVER_HOME.value,
            avatar_ascii="""
 /^ ^\\
/ 0 0 \\
V\\ Y /V
 / - \\
 |    \\
 || (__V
            """.strip(),
            image_url="https://images.unsplash.com/photo-1583511655857-d19b40a7a54e?w=600&auto=format&fit=crop&q=80",
            match_probability=0.92,
        ),
        AnimalProfile(
            id="pet_rabbit_mochi",
            name="Mochi",
            species=Species.RABBIT.value,
            breed="Holland Lop",
            age=1.0,
            gender="Female",
            bio="Floppy ears, spicy attitude. Will thump aggressively if dinner is 30 seconds late. Master of the 360-degree aerial binky. Will trade nose boops for fresh cilantro.",
            location="Meadow Glen",
            distance_km=4.1,
            energy_level=4,
            cuddle_factor=3,
            treat_motivation=5,
            vocal_score=1,
            quirks=[
                "Chews through apple tree twigs at warp speed",
                "Melts into a furry puddle when head is stroked",
                "Does high-speed bunny hops called 'binkies'",
            ],
            favorite_toys=["Cardboard tunnel maze", "Willow ball", "Stacking cups with hidden treats"],
            favorite_treats=["Cilantro bunches", "Dried strawberry slices", "Timothy hay clover tops"],
            badges=["Binky Master", "Floppy Ears", "Litter Box Trained", "Microchipped"],
            is_rescue=True,
            shelter_name="House Rabbit Network Rescue",
            looking_for=LookingFor.FOREVER_HOME.value,
            avatar_ascii="""
 (\\_/)
 ( 'x' )
 c(\")(\")
            """.strip(),
            image_url="https://images.unsplash.com/photo-1585110396000-c9ffd4e4b308?w=600&auto=format&fit=crop&q=80",
            match_probability=0.80,
        ),
        AnimalProfile(
            id="pet_raccoon_bandit",
            name="Bandit",
            species=Species.RACCOON.value,
            breed="Trash Panda Extraordinaire",
            age=2.5,
            gender="Male",
            bio="One animal's trash is another animal's Michelin 3-star feast. Expert lockpicker. Will wash my grapes in your water bowl before consuming. Looking for a partner in nighttime heists.",
            location="Behind the Italian Bakery",
            distance_km=0.8,
            energy_level=4,
            cuddle_factor=2,
            treat_motivation=5,
            vocal_score=3,
            quirks=[
                "Has dexterous tiny hands that can open twist-off jars",
                "Washer of all food items",
                "Climbs drain pipes effortlessly",
            ],
            favorite_toys=["Shiny foil balls", "Twist-tie rings", "Empty marshmallow bags"],
            favorite_treats=["Marshmallows", "Grapes", "Leftover pizza crust"],
            badges=["Night Owl", "Master Locksmith", "Spicy Personality", "Crime Partner"],
            is_rescue=False,
            looking_for=LookingFor.CRIME_PARTNER.value,
            avatar_ascii="""
 [o.o]
  /\"\"\"\\
 ( ||| )
            """.strip(),
            image_url="https://images.unsplash.com/photo-1497752531616-c3afd9760a11?w=600&auto=format&fit=crop&q=80",
            match_probability=0.68,
        ),
        AnimalProfile(
            id="pet_parrot_captain",
            name="Captain Flint",
            species=Species.PARROT.value,
            breed="African Grey",
            age=12.0,
            gender="Male",
            bio="Vocabulary of 400+ words, mimics microwave beeps with 100% fidelity. Former ship mascot (self-proclaimed). Looking for someone to converse with about global geopolitical strategy.",
            location="Aviation Aviary",
            distance_km=6.3,
            energy_level=3,
            cuddle_factor=2,
            treat_motivation=4,
            vocal_score=5,
            quirks=[
                "Mimics ringtones when phone is completely silent",
                "Laughs evil laugh at dramatic moments in movies",
                "Demands walnut bribes before saying 'Please'",
            ],
            favorite_toys=["Wooden puzzle blocks", "Stainless steel bell", "Rope climbing spiral"],
            favorite_treats=["Whole walnuts", "Pistachios", "Sweet corn cob"],
            badges=["Genius IQ", "Polyglot", "Microwave Impersonator", "Live to 60"],
            is_rescue=False,
            looking_for=LookingFor.PLAYDATE.value,
            avatar_ascii="""
   (o>
  //\\
  V_/_
            """.strip(),
            image_url="https://images.unsplash.com/photo-1552728089-57bdde30beb3?w=600&auto=format&fit=crop&q=80",
            match_probability=0.70,
        ),
        AnimalProfile(
            id="pet_hedgehog_sonic",
            name="Sprout",
            species=Species.HEDGEHOG.value,
            breed="African Pygmy Hedgehog",
            age=1.2,
            gender="Male",
            bio="I look like a prickle ball when nervous, but once I get your scent, I unroll into a soft belly of love. Passionate treadmill runner (only between 1 AM and 3 AM).",
            location="Quill Forest Loft",
            distance_km=3.1,
            energy_level=3,
            cuddle_factor=3,
            treat_motivation=4,
            vocal_score=1,
            quirks=[
                "Does the 'anointing' foam dance when smelling something new",
                "Fits comfortably in a coffee mug",
                "Rolls into a spike ball when surprised",
            ],
            favorite_toys=["Silent running saucer wheel", "Fleece cuddle sack", "Cardboard paper towel roll"],
            favorite_treats=["Freeze-dried mealworms", "Scrambled egg", "Baby food chicken puree"],
            badges=["Pocket Sized", "Spiky Sweetheart", "Midnight Runner", "Friend Shaped"],
            is_rescue=True,
            shelter_name="Prickles & Paws Sanctuary",
            looking_for=LookingFor.FOREVER_HOME.value,
            avatar_ascii="""
 . - ~ - .
(  • ᴥ •  )
 ` - . - '
            """.strip(),
            image_url="https://images.unsplash.com/photo-1548767797-d8c844163c4c?w=600&auto=format&fit=crop&q=80",
            match_probability=0.82,
        ),
        AnimalProfile(
            id="pet_cat_cleo",
            name="Cleo",
            species=Species.CAT.value,
            breed="Calico",
            age=2.2,
            gender="Female",
            bio="Professional biscuit maker with 5-star Yelp reviews. Purrs like a small motorized scooter. Will knead your thighs until your circulation stops. Adopt me and I will love you forever!",
            location="Whiskers Way",
            distance_km=2.8,
            energy_level=3,
            cuddle_factor=5,
            treat_motivation=4,
            vocal_score=4,
            quirks=[
                "Makes 10,000 biscuits a day on warm fleece blankets",
                "Trills 'brrr-meow' whenever you enter the room",
                "Chirps at pigeons through the double pane window",
            ],
            favorite_toys=["Feather wand with bell", "Catnip banana", "Cardboard scratcher lounger"],
            favorite_treats=["Churu chicken puree tubes", "Tuna flakes", "Catnip bubbles"],
            badges=["Adoptable Now", "Purr Machine", "Baker of Biscuits", "Spayed", "Vaccinated"],
            is_rescue=True,
            shelter_name="Golden State Kitty Rescue",
            looking_for=LookingFor.FOREVER_HOME.value,
            avatar_ascii="""
 /\\_/\\
( ='.'= )
(\")_(\")
            """.strip(),
            image_url="https://images.unsplash.com/photo-1533738363-b7f9aef128ce?w=600&auto=format&fit=crop&q=80",
            match_probability=0.90,
        ),
        AnimalProfile(
            id="pet_ferret_ziggy",
            name="Ziggy",
            species=Species.FERRET.value,
            breed="Standard Sable Ferret",
            age=1.8,
            gender="Male",
            bio="Long noodle of pure chaotic joy! The Weasel War Dance champion 2025. If keys or socks go missing in your home, check behind the couch—that is my personal dragon hoard.",
            location="Tube City Burrows",
            distance_km=4.7,
            energy_level=5,
            cuddle_factor=4,
            treat_motivation=4,
            vocal_score=2,
            quirks=[
                "Does the sideways hopping war dance with mouth open",
                "Stashes rubber items under the dishwasher",
                "Liquid spine enables sleeping in 90-degree angles",
            ],
            favorite_toys=["Dryer hose tunnels", "Ball pit with plastic balls", "Stolen car keys"],
            favorite_treats=["Salmon oil drops", "Freeze-dried duck hearts", "Egg yolk"],
            badges=["Noodle Cat", "War Dancer", "Hoard Collector", "Hypnotic Flex"],
            is_rescue=False,
            looking_for=LookingFor.CRIME_PARTNER.value,
            avatar_ascii="""
 (\\___/)
  (o o)
   \\_/===\\________
          \\________)
            """.strip(),
            image_url="https://images.unsplash.com/photo-1505628346881-b72b27e84530?w=600&auto=format&fit=crop&q=80",
            match_probability=0.78,
        ),
        AnimalProfile(
            id="pet_duck_quackers",
            name="Sir Waddlesworth",
            species=Species.DUCK.value,
            breed="Pekin Duck",
            age=1.0,
            gender="Male",
            bio="Majestic white feathered gentleman. Wiggles tail feathers when pleased. Highly skilled in synchronized splashing and consuming frozen peas from open hands.",
            location="Willow Pond",
            distance_km=1.9,
            energy_level=3,
            cuddle_factor=3,
            treat_motivation=5,
            vocal_score=4,
            quirks=[
                "Rapid tail-wagging whenever approaching water",
                "Follows human footsteps like a loyal feathered shadow",
                "Quacks in varying pitches to express philosophical opinions",
            ],
            favorite_toys=["Floating mirror", "Kiddie pool", "Rain showers"],
            favorite_treats=["Sweet green peas", "Mealworms in water", "Watermelon rinds"],
            badges=["Pond Royalty", "Wiggle Champion", "Pea Hunter", "Quack-tastic"],
            is_rescue=True,
            shelter_name="Feathered Friends Sanctuary",
            looking_for=LookingFor.PLAYDATE.value,
            avatar_ascii="""
  <(o )___
   ( ._> /
    `---'
            """.strip(),
            image_url="https://images.unsplash.com/photo-1555852095-64e7428df0fa?w=600&auto=format&fit=crop&q=80",
            match_probability=0.84,
        ),
    ]
