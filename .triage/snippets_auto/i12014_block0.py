class Point:
    def __eq__(self, other):
        return isinstance(other, Point) and self.x == other.x


class MyPoint(Point):
    def __hash__(self):
        return hash(self.x)
