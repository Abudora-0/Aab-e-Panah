class MinHeap:
    # time: O(1)
    def __init__(self):
        self.items = []

    # time: O(log n)
    def push(self, key, value):
        self.items.append((key, value))
        child_index = len(self.items) - 1
        while child_index > 0:
            parent_index = (child_index - 1) // 2
            if self.items[parent_index] <= self.items[child_index]:
                break
            self.items[parent_index], self.items[child_index] = (
                self.items[child_index],
                self.items[parent_index],
            )
            child_index = parent_index

    # time: O(log n)
    def pop_min(self):
        if not self.items:
            return None
        smallest = self.items[0]
        last_item = self.items.pop()
        if self.items:
            self.items[0] = last_item
            parent_index = 0
            while True:
                left_index = parent_index * 2 + 1
                right_index = left_index + 1
                smallest_index = parent_index
                if (left_index < len(self.items)
                        and self.items[left_index] < self.items[smallest_index]):
                    smallest_index = left_index
                if (right_index < len(self.items)
                        and self.items[right_index] < self.items[smallest_index]):
                    smallest_index = right_index
                if smallest_index == parent_index:
                    break
                self.items[parent_index], self.items[smallest_index] = (
                    self.items[smallest_index],
                    self.items[parent_index],
                )
                parent_index = smallest_index
        return smallest

    # time: O(1)
    def peek_min(self):
        if not self.items:
            return None
        return self.items[0]

    # time: O(1)
    def size(self):
        return len(self.items)

    # time: O(1)
    def is_empty(self):
        return len(self.items) == 0
