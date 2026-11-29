"""The words the AI can pick from when tagging a photo.

CLIP compares each photo with every label here and returns the closest matches. A photo can
only get a tag that's in this list, so add words here to widen what TagLens can recognise.
Keep them short and in lower case.
"""

LABELS = [
    # people
    "person", "people", "man", "woman", "child", "baby", "crowd", "family", "portrait", "selfie",
    "wedding", "party", "graduation", "team", "student",
    # animals
    "dog", "cat", "bird", "horse", "cow", "sheep", "fish", "rabbit", "monkey", "elephant", "lion",
    "tiger", "bear", "deer", "butterfly", "insect", "spider", "snake", "turtle", "duck", "owl",
    "parrot", "squirrel", "wildlife", "pet",
    # nature and places
    "beach", "sea", "ocean", "lake", "river", "waterfall", "mountain", "forest", "tree", "flower",
    "garden", "grass", "field", "desert", "snow", "sky", "clouds", "sunset", "sunrise", "night",
    "stars", "rain", "fog", "rock", "island", "cave", "park", "farm", "countryside", "jungle",
    "highway", "mountain road", "hills", "valley", "meadow", "coast", "cliff", "harbour", "dusk",
    "golden hour", "sunlight", "silhouette", "autumn", "winter", "snowy landscape", "misty morning",
    "village", "rural", "cabin", "wooden house",
    # city and buildings
    "city", "street", "building", "skyscraper", "bridge", "house", "castle", "church", "temple",
    "mosque", "tower", "road", "traffic", "market", "shop", "restaurant", "cafe", "airport",
    "train station", "stadium", "museum", "school", "office", "hospital", "kitchen", "bedroom",
    "bathroom", "living room", "balcony", "stairs", "window", "door",
    # vehicles
    "car", "bus", "truck", "bicycle", "motorcycle", "train", "airplane", "boat", "ship",
    "helicopter", "scooter", "taxi", "sports car", "supercar", "luxury car", "classic car", "race car",
    "tank", "military vehicle", "armored vehicle", "fighter jet", "military aircraft", "warship",
    "submarine", "tractor", "van", "camper van", "police car", "fire truck", "locomotive", "wheel",
    "headlights", "license plate", "racing",
    # military and weapons
    "military", "army", "soldier", "weapon", "gun", "rifle", "war", "uniform", "scale model",
    "miniature",
    # food and drink
    "food", "pizza", "burger", "salad", "cake", "dessert", "ice cream", "bread", "fruit",
    "vegetables", "coffee", "tea", "drink", "wine", "beer", "breakfast", "dinner", "sushi", "pasta",
    "rice", "chocolate", "sandwich", "soup", "meat",
    # objects and technology
    "laptop", "computer", "phone", "keyboard", "screen", "camera", "headphones", "television",
    "robot", "book", "notebook", "paper", "pen", "desk", "chair", "table", "sofa", "bed", "lamp",
    "clock", "bag", "backpack", "shoes", "clothes", "hat", "glasses", "watch", "jewellery",
    "bottle", "cup", "plate", "umbrella", "toy", "guitar", "piano", "drums", "ball", "bike helmet",
    "tools", "flowers in a vase", "candle", "balloon", "gift", "poster", "painting", "sculpture",
    # activities and events
    "sport", "football", "basketball", "tennis", "swimming", "running", "cycling", "yoga", "gym",
    "hiking", "camping", "skiing", "surfing", "dancing", "concert", "festival", "fireworks",
    "meeting", "presentation", "workshop", "conference", "travel", "holiday", "christmas", "birthday",
    # images of things
    "text", "document", "screenshot", "diagram", "chart", "map", "logo", "drawing", "cartoon",
    "architecture", "art",
    "fashion", "nature", "landscape", "cityscape",
]

# Remove accidental repeats but keep the order.
LABELS = list(dict.fromkeys(LABELS))
