"""Prices by name: the search box, and the text the game copies when the player presses Ctrl+C over an item."""
import difflib
import re

LINE = '--------'       # the game puts this between the parts of a copied item


def search(table, words, limit=6):
    """Names that contain every typed word: those that start with the text first, then the dearest."""
    text = words.lower().strip()
    if len(text) < 2:
        return []
    found = [n for n in table if all(w in n.lower() for w in text.split())]
    return sorted(found, key=lambda n: (not n.lower().startswith(text), -table[n]['chaos']))[:limit]


def read_item(table, text):
    """(title, name in the table or None, stack size) of a copied item, or None when the text is not an item."""
    lines = [s.strip() for s in text.replace('\r', '').split('\n')]
    if LINE not in lines[:8]:
        return None
    head = [s.removeprefix('Superior ') for s in lines[:lines.index(LINE)] if s]
    if len(head) < 2 or not all(':' in s for s in head[:2]):    # item class and rarity come first, in any language
        return None
    names = [s for s in head if ': ' not in s]
    if not names:
        return None
    level = re.search(r'^Level: (\d+)', text, re.M)
    stack = re.search(r'^Stack Size: ([\d,. \xa0]+)/', text, re.M)
    count = int(re.sub(r'\D', '', stack[1]) or 1) if stack else 1
    tries = [' '.join(names)] + names       # uniques are listed as "name base type"
    if level:
        tries += [f'{n} (Level {level[1]})' for n in names]
    return ' '.join(names), next((n for n in tries if n in table), None), count


def plain(text):
    return re.sub(r'[^a-z0-9]', '', text.lower())


class Names:
    """Finds item names in lines read from the screen, where a letter or a space may be wrong."""

    def __init__(self, table):
        self.keys = {plain(n): n for n in table}
        self.known = {}

    def one(self, text):
        key = plain(text)
        if key in self.keys or len(key) < 8:
            return self.keys.get(key)
        if key not in self.known:
            digits = re.sub(r'\D', '', key)     # a wrong level is a wrong price, so numbers must be exact
            near = [k for k in difflib.get_close_matches(key, self.keys, 2, .88) if re.sub(r'\D', '', k) == digits]
            score = [difflib.SequenceMatcher(None, k, key).ratio() for k in near]
            self.known[key] = self.keys[near[0]] if near and (len(near) == 1 or score[0] - score[1] > .04) else None
            if len(self.known) > 5000:
                self.known.clear()
                return self.one(text)
        return self.known[key]

    def line(self, text):
        """(name, count) of '3x Orb of Alchemy' or 'Orb of Alchemy', or None."""
        name, count = self.one(text), 1
        if not name and (m := re.match(r'([\dIilL|]{1,5}) ?[xX×] ?(.+)', text)):     # a 1 is often read as I or l
            name, count = self.one(m[2]), int(re.sub('[IilL|]', '1', m[1]))
        return (name, count) if name else None

    def lines(self, found):
        """[(box, name, count)] for [(box, text)]. A unique has its name on one line and its base type under it."""
        out = []
        for box, text in found:
            hit = self.line(text)
            if not hit:
                x0, y0, x1, y1 = box
                for (a0, b0, a1, _), below in found:
                    if 0 < b0 - y0 < 2 * (y1 - y0) and a0 < x1 and x0 < a1 and plain(text + below) in self.keys:
                        hit = self.keys[plain(text + below)], 1
            if hit:
                out.append((box, *hit))
        return out
