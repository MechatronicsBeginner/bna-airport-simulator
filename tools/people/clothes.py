"""What passengers wear on a winter's day, for the tools that place them. Colours are written as on screen (sRGB)."""
PERSONS = ["suit_a", "suit_b", "man_a", "man_b", "man_c", "woman_a", "woman_b", "woman_c", "woman_d"]
OLD = ("man_b", "woman_c")
TOPS = ["23283a", "2c2c2f", "5a1f28", "2f4a3c", "8a6f4d", "6d7076", "34507a", "d8d2c4", "16171a", "4d4a2e", "7b3b2a", "b9bcc2", "1d3f4f", "9a8f82", "3c2a45"]
BOTTOMS = ["1c2436", "26282d", "3a4a63", "5b5344", "17181b", "746a58", "2d3a52"]
SHIRTS = ["d9d6cf", "8f97a3", "b7c3d1", "3b3f46", "e6e2d8", "6b2e33"]
HAIR = ["1b1310", "2a1c14", "3a281b", "0f0d0c", "57422c", "8a6a44", "4a2a1a"]
GREY = ["b9b5ae", "8f8a83", "d2cec6"]
CASES = ["15161a", "1c2338", "5a1a22", "3a3d42", "23504f", "a7a9ab", "7c2f52", "c0752a"]


def dressed(person, rng):
    """Jacket, trousers, shirt, hair and case."""
    return [str(rng.choice(colours)) for colours in (TOPS, BOTTOMS, SHIRTS, GREY if person in OLD else HAIR, CASES)]
