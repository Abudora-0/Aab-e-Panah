# This file holds the aid request model.


class AidRequest:
    def __init__(
        self,
        request_id,
        area_name,
        needs,
        severity,
        created_at,
        status="WAITING",
        area_id=None,
        linked_area_name=None,
    ):
        self.request_id = request_id
        self.area_name = area_name
        self.needs = needs
        self.severity = severity
        self.created_at = created_at
        self.status = status
        self.served_at = None
        self.area_id = area_id
        self.linked_area_name = linked_area_name
