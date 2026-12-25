from backend.structures.linked_list import LinkedList


class AreaNode:
    # time: O(1)
    def __init__(self, area_id, name, level, parent=None):
        self.area_id = area_id
        self.name = name
        self.level = level
        self.parent = parent
        self.children = LinkedList()
        self.pcode = None
        self.lat = None
        self.lng = None
        self.exposed_people = None
        self.exposed_percent = None
        self.exposed_from = None
