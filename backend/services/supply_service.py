from backend.algorithms.sorting import merge_sort
from backend.database import camp_repository
from backend.database import supply_repository
from backend.logging_tools.action_names import ActionNames
from backend.logging_tools.actor import current_actor
from backend.models.supply_batch import SupplyBatch
from backend.structures.min_heap import MinHeap


# What a camp must not run out of. Water and food are counted in days, and
# medicine as the share of people covered.
NEED_LIMITS = {"Water": 3, "Food": 3, "Medicine": 1}


def describe_need(need, ratio, people):
    if ratio == 0:
        return "No " + need.lower()
    if need == "Medicine":
        return "Medicine for " + str(int(ratio * people)) + " of " + str(people)
    return need + " for " + format(ratio, ".1f") + " days"


def get_supply_sort_key(batch):
    return batch.expiry_days, batch.batch_id


class SupplyService:
    def __init__(self, undo_manager, audit_logger):
        self.undo_manager = undo_manager
        self.audit_logger = audit_logger

    def load_camp_with_supplies(self, camp_id):
        camp = camp_repository.load_camp(camp_id)
        if camp is None:
            return None
        batches = supply_repository.load_supplies_for_camp(camp_id)
        batches = merge_sort(batches, get_supply_sort_key)
        for batch in batches:
            camp.add_supply(batch)
        return camp

    def add_supply(self, camp_id, item_name, quantity, expiry_days):
        camp = camp_repository.load_camp(camp_id)
        if camp is None:
            return None
        batch_id = supply_repository.insert_supply(
            camp_id,
            item_name,
            quantity,
            expiry_days,
        )
        batch = SupplyBatch(batch_id, item_name, quantity, expiry_days)
        camp.add_supply(batch)
        details = item_name + " for " + camp.name
        self.undo_manager.record_action(
            ActionNames.ADD_SUPPLY,
            str(batch_id),
            details,
        )
        self.audit_logger.log_action(
            current_actor(),
            ActionNames.ADD_SUPPLY,
            str(batch_id),
            details,
        )
        return batch

    def issue_supplies(self, camp_id, item_name, amount):
        camp = self.load_camp_with_supplies(camp_id)
        if camp is None:
            return None

        matching = []
        total = 0
        for batch in camp.supply_list():
            # Expired stock is never handed out.
            if (batch.item_name.lower() == item_name.lower()
                    and batch.expiry_days >= 0):
                matching.append(batch)
                total += batch.quantity

        if total < amount:
            message = (
                "Not enough " + item_name + ": only " + str(total)
                + " available and in date"
            )
            return {"ok": False, "message": message}

        matching = merge_sort(matching, get_supply_sort_key)
        stored_item_name = matching[0].item_name
        remaining = amount
        updates = []
        deletions = []
        used = 0
        for batch in matching:
            if remaining == 0:
                break
            used += 1
            if batch.quantity <= remaining:
                remaining -= batch.quantity
                camp.remove_supply(batch)
                deletions.append((batch.batch_id, batch.quantity))
            else:
                old_quantity = batch.quantity
                batch.quantity -= remaining
                remaining = 0
                updates.append(
                    (batch.batch_id, old_quantity, batch.quantity)
                )

        if not supply_repository.apply_supply_changes(updates, deletions):
            return {
                "ok": False,
                "message": "The stock just changed. Check it and try again.",
            }
        changed_batches = set()
        for change in updates + deletions:
            changed_batches.add(str(change[0]))
        self.undo_manager.remove_records(ActionNames.ADD_SUPPLY, changed_batches)
        self.audit_logger.log_action(
            current_actor(),
            ActionNames.ISSUE_SUPPLIES,
            str(camp_id),
            "Issued " + str(amount) + " " + stored_item_name,
        )
        return {
            "ok": True,
            "message": "Issued " + str(amount) + " " + stored_item_name,
            "batches_used": used,
        }

    # Returns how many expired batches were removed, or None for no such camp.
    def discard_expired(self, camp_id):
        camp = self.load_camp_with_supplies(camp_id)
        if camp is None:
            return None
        expired = [
            batch for batch in camp.supply_list() if batch.expiry_days < 0
        ]
        if not expired:
            return 0
        deletions = [(batch.batch_id, batch.quantity) for batch in expired]
        if not supply_repository.apply_supply_changes([], deletions):
            return 0
        self.undo_manager.remove_records(
            ActionNames.ADD_SUPPLY,
            {str(batch.batch_id) for batch in expired},
        )
        self.audit_logger.log_action(
            current_actor(),
            ActionNames.DISCARD_SUPPLIES,
            str(camp_id),
            "Removed " + str(len(expired)) + " expired batches",
        )
        return len(expired)

    # Camps running short, the most urgent first. The heap key is the lowest
    # share of any need, so a camp with no water comes before one with a little.
    # time: O(b + c log c), for b batches and c camps
    def shortages(self):
        catalogue = {
            item["name"].lower(): item
            for item in supply_repository.load_items()
        }
        covered = {}
        for camp_id, item_name, quantity in supply_repository.load_usable_stock():
            item = catalogue.get(item_name.lower())
            if item is None or not item["need"]:
                continue
            key = (camp_id, item["need"])
            covered[key] = covered.get(key, 0) + quantity * item["covers"]

        heap = MinHeap()
        found = {}
        for camp in camp_repository.load_all_camps():
            people = camp.current_occupancy
            if people <= 0:
                continue
            short = []
            urgency = 1
            for need, limit in NEED_LIMITS.items():
                ratio = covered.get((camp.camp_id, need), 0) / people
                if ratio < limit:
                    short.append(describe_need(need, ratio, people))
                    urgency = min(urgency, ratio / limit)
            if short:
                found[camp.camp_id] = {
                    "camp_id": camp.camp_id,
                    "name": camp.name,
                    "people": people,
                    "short": short,
                }
                # Among equally empty camps, the fuller one goes first.
                heap.push((urgency, -people), camp.camp_id)

        result = []
        while not heap.is_empty():
            result.append(found[heap.pop_min()[1]])
        return result
