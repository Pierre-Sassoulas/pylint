class Point:
    def __eq__(self, other):
        return isinstance(other, Point) and self.x == other.x

    def __hash__(self):
        return hash((self.x, self.tag))  # `tag` is not compared
