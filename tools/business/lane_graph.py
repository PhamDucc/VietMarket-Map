"""Join only explicit OSM lane aliases with exactly one geometry in the historic ward."""

import re
from collections import defaultdict

from alley_points import Alleys, canonical, parent_of
from location_checks import LANE


def chain(name):
    parents = [name]
    while len(parents) < 4 and (parent := parent_of(parents[-1])):
        parents.append(parent)
    return list(reversed(parents))


class Network(Alleys):
    def __init__(self, matcher, raw):
        super().__init__(matcher.geo, raw)
        self.matcher = matcher
        self.aliases = defaultdict(set)
        self.compact = defaultdict(set)
        for key, ways in self.geo.roads.items():
            if not LANE.search(key):
                continue
            label = canonical(key)
            self.aliases[label].add(key)
            if c := re.fullmatch(r"(ngách|hẻm) (\d+(?:/\d+){1,2}) (.+)", label):
                self.compact[(c[1], c[2].replace("/", ""), c[3])].add(label)
            if m := re.fullmatch(
                r"hẻm (\d+[a-z]?/\d+[a-z]?)/([1-9]\d{0,3}) (.+)", label
            ):
                self.children[f"ngách {m[1]} {m[3]}"][int(m[2])].extend(ways)

    def hint(self, parts, region):
        matches = [
            name for name in self.compact.get(parts, ()) if self.route(name, region)
        ]
        return matches[0] if len(matches) == 1 else None

    def route(self, label, region):
        options = []
        for raw in sorted(self.aliases.get(label, ())):
            record = self.matcher.context("", region, [("1", raw)])
            if record and record["label"] == raw and record["method"] == "alley":
                options.append(record)
        return options[0] if len(options) == 1 else None
