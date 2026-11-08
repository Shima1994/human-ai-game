# Each round's board is fixed in advance -- both the 16-word set and every
# word's target/neutral/bomb role are decided here, not drawn at random.
# Only the on-screen grid position is randomized at deal time (see
# sample_fixed_round_words in core/game_logic.py). One board per round; the
# order of the four boards is set per participant by the counterbalanced
# assignment (core/assignment.py, Williams design).
#
# Word type ("abstract"/"concrete") comes from the concreteness ratings of
# Brysbaert, Warriner and Kuperman (2014): a word is abstract if its mean
# rating is 2.50 or lower and concrete if it is 4.00 or higher; words in
# between were not used. Every board has 8 abstract and 8 concrete words.
ROUND_BOARDS = {
    1: {
        "id": "B01",
        "name": "Communication, performance, and social commitment",
        "target": [
            ("Honesty", "abstract"),
            ("Promise", "abstract"),
            ("Mirror", "concrete"),
            ("Ring", "concrete"),
            ("Whistle", "concrete"),
        ],
        "neutral": [
            ("Boredom", "abstract"),
            ("Loyalty", "abstract"),
            ("Doubt", "abstract"),
            ("Idea", "abstract"),
            ("Mood", "abstract"),
            ("Chocolate", "concrete"),
            ("Chair", "concrete"),
            ("Stadium", "concrete"),
            ("Pen", "concrete"),
        ],
        "bomb": [
            ("Blame", "abstract"),
            ("Police", "concrete"),
        ],
    },
    2: {
        "id": "B02",
        "name": "Direction, movement, and decision-making",
        "target": [
            ("Purpose", "abstract"),
            ("Effort", "abstract"),
            ("Compass", "concrete"),
            ("Lever", "concrete"),
            ("Antenna", "concrete"),
        ],
        "neutral": [
            ("Risk", "abstract"),
            ("Theory", "abstract"),
            ("Destiny", "abstract"),
            ("Focus", "abstract"),
            ("Guilt", "abstract"),
            ("Car", "concrete"),
            ("Castle", "concrete"),
            ("Clock", "concrete"),
            ("Helmet", "concrete"),
        ],
        "bomb": [
            ("Freedom", "abstract"),
            ("Robot", "concrete"),
        ],
    },
    3: {
        "id": "B03",
        "name": "Emotion, nature, and animals",
        "target": [
            ("Kindness", "abstract"),
            ("Peace", "abstract"),
            ("Penguin", "concrete"),
            ("Honey", "concrete"),
            ("Spider", "concrete"),
        ],
        "neutral": [
            ("Pride", "abstract"),
            ("Anger", "abstract"),
            ("Belief", "abstract"),
            ("Secret", "abstract"),
            ("Shoe", "concrete"),
            ("Lantern", "concrete"),
            ("Pumpkin", "concrete"),
            ("Lens", "concrete"),
            ("Luck", "abstract"),
        ],
        "bomb": [
            ("Resolution", "abstract"),
            ("Mouse", "concrete"),
        ],
    },
    4: {
        "id": "B04",
        "name": "Knowledge, private life, and everyday settings",
        "target": [
            ("Privacy", "abstract"),
            ("Memory", "abstract"),
            ("Hospital", "concrete"),
            ("Garden", "concrete"),
            ("Pillow", "concrete"),
        ],
        "neutral": [
            ("Justice", "abstract"),
            ("Courage", "abstract"),
            ("Value", "abstract"),
            ("Duty", "abstract"),
            ("Concept", "abstract"),
            ("Bridge", "concrete"),
            ("Bucket", "concrete"),
            ("Bottle", "concrete"),
            ("Sofa", "concrete"),
        ],
        "bomb": [
            ("Method", "abstract"),
            ("Moon", "concrete"),
        ],
    },
}


def all_round_board_words():
    """Every word used anywhere in the 4 fixed round boards, lowercased --
    used to keep the tutorial's own small word set disjoint from the real
    experiment's words."""
    words = set()
    for board in ROUND_BOARDS.values():
        for role in ("target", "neutral", "bomb"):
            for word, _word_type in board[role]:
                words.add(word.lower())
    return words
