"""领域模型：与 data/*.csv 字段一一对应的数据结构。

本模块只定义"数据长什么样"，不包含任何业务计算，也不包含任何具体的
数值参数——所有数值都来自 data/ 目录下的 CSV 文件。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ItemType(str, Enum):
    """物料类型。"""

    FINISHED_GOOD = "FG"      # 成品
    SUBASSEMBLY = "SA"        # 子装配
    COMPONENT = "COM"         # 采购件


class LotRule(str, Enum):
    """批量规则。"""

    LFL = "LFL"   # Lot-for-Lot，逐批
    FOQ = "FOQ"   # Fixed Order Quantity，固定批量
    POQ = "POQ"   # Periodic Order Quantity，固定周期


@dataclass(frozen=True)
class Item:
    """物料主数据，对应 data/items.csv 的一行。"""

    item_id: str
    name: str
    item_type: ItemType
    uom: str
    lead_time_weeks: int
    lot_rule: LotRule
    lot_size: int
    safety_stock: int
    initial_inventory: int


@dataclass(frozen=True)
class BomLink:
    """BOM 父子关系，对应 data/bom.csv 的一行。"""

    parent_id: str
    child_id: str
    qty_per: int


@dataclass(frozen=True)
class MpsRecord:
    """主生产计划的一条需求记录，对应 data/mps.csv 的一行。"""

    week: int
    item_id: str
    quantity: int


@dataclass(frozen=True)
class Supplier:
    """供应商发运参数，对应 data/suppliers.csv 的一行。"""

    item_id: str
    supplier_id: str
    ship_lead_time_weeks: int
    min_batch: int
    max_batch: int


@dataclass(frozen=True)
class LogisticsParams:
    """入厂物流参数，对应 data/logistics.csv。"""

    dock_count: int
    unload_time_mean: float
    unload_time_std: float
    arrival_delay_mean: float
    arrival_delay_std: float
    truck_capacity: int
