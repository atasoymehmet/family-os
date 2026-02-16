from enum import Enum


class ChannelType(str, Enum):
    FAMILY_GROUP = "FAMILY_GROUP"
    PARENT_PRIVATE = "PARENT_PRIVATE"


class Sensitivity(str, Enum):
    SAFE = "safe"
    ROMANTIC = "romantic"
    ADULT = "adult"


class TaskStatus(str, Enum):
    TODO = "TODO"
    DONE = "DONE"
    SKIPPED = "SKIPPED"


class DailyPlanStatus(str, Enum):
    DRAFT = "DRAFT"
    APPROVED = "APPROVED"
